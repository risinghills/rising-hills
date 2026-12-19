"""라이징힐즈 전 채널(대표·공식·직원 블로그) 글 목록을 모아 홈페이지 데이터로 저장한다.

usage: python tools/sync_channels.py
읽는 것: content/channels.json (대표만 수정)
만드는 것
  content/company_posts.json : 전 채널 누적 글 목록(제목·주소·날짜·작성자·짧은 소개). 직원 자동화가 '회사 전체 중복 검사'에 쓴다.
  content/team_posts.json    : 홈페이지에 싣는 직원 글(아래 검사를 통과한 것만)
  dist/channels.json, dist/company-posts.json : 위 내용을 공개 주소로(직원 PC가 매일 내려받음)
직원 글 게재 검사(공개 화면을 다시 읽어 확인 — 직원 PC의 검수 기록을 믿지 않고 대표 쪽에서 재검증)
  ① 직원 블로그 주소·RSS 와 글 주소가 일치 ② 소속 표시 줄(RH_STAFF_DISCLOSURE)과 작성자 이름 ③ 작성자 상자(RH_AUTHOR_CTA)
  ④ 카테고리가 그 직원 분야 ⑤ 본문 1,500자 이상 ⑥ '참고:' 공식 출처 줄 ⑦ 금지 표현(보장·100%·무조건·1위 보장 등) 없음
  ⑧ block_urls 에 없음. 한 번 통과한 글도 매번 다시 확인해 공개 글이 사라지거나 바뀌어 검사에 떨어지면 홈페이지에서 내린다.
  (단, 그날 공개 화면을 못 읽은 경우는 기존 게재를 유지한다)
본문은 복제하지 않는다(제목·주소·작성자·날짜·첫 문단 110자만).
출력 마지막 줄: changed / unchanged / kept(읽기 실패로 기존 유지) + 직원별 오늘 발행 여부(대표 알림용)
"""
import json, re, html, pathlib, urllib.request, urllib.error, urllib.parse, email.utils, datetime, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT, DIST = ROOT / "content", ROOT / "dist"
CH = CONTENT / "channels.json"
COMPANY = CONTENT / "company_posts.json"
TEAM = CONTENT / "team_posts.json"
KST = datetime.timezone(datetime.timedelta(hours=9))
CAT_KEY = {"플레이스 마케팅": "place", "스마트스토어 마케팅": "smartstore", "병의원 마케팅": "medical", "GEO·AI 검색 마케팅": "geo"}
FIELD_CATS = {"place": {"place"}, "smartstore": {"smartstore"}, "medical_geo": {"medical", "geo"},
              "all": {"place", "smartstore", "medical", "geo"}}
# "순위 보장 없음"·"보장하지 않습니다"처럼 부정하는 문장은 통과(2026-12-09 Codex 지적: 오탐)
NEG = r"(?!\s*(?:은|는|을|를|이|가)?\s*(?:없|하지|않|불가|금지|아님|못|어렵))"
FORBIDDEN = re.compile(r"(순위\s*보장" + NEG + r"|1위\s*보장" + NEG + r"|100\s*%|무조건|완벽\s*보장" + NEG + r"|부작용\s*없)")
UA = {"User-Agent": "Mozilla/5.0 (risinghills site build)"}


def get(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read().decode("utf-8", "replace")


def unescape_all(v):
    """티스토리 RSS는 제목의 '·'를 '&amp;middot;'처럼 두 번 변환해 보낸다 → 더 바뀌지 않을 때까지 푼다(최대 3번)."""
    for _ in range(3):
        u = html.unescape(v)
        if u == v:
            break
        v = u
    return v.strip()


def text_of(fragment):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def blurb(desc_html):
    for p in re.findall(r"<p[^>]*>(.*?)</p>", desc_html, re.S):
        t = text_of(p)
        if len(t) >= 40 and t != "3줄 요약" and "라이징힐즈 소속 직원이 직접 작성" not in t:
            break
    else:
        t = text_of(desc_html)
    t = re.sub(r"^3줄 요약\s*", "", t)
    return (t[:110].rstrip() + "…") if len(t) > 112 else t


def read_rss(rss):
    x = get(rss)
    out = []
    for item in re.findall(r"<item>(.*?)</item>", x, re.S):
        def tag(name):
            m = re.search(rf"<{name}>(.*?)</{name}>", item, re.S)
            v = m.group(1).strip() if m else ""
            v = re.sub(r"^<!\[CDATA\[|\]\]>$", "", v)
            if name == "description":
                return html.unescape(v).strip()
            return unescape_all(v)
        try:
            dtm = email.utils.parsedate_to_datetime(tag("pubDate")).astimezone(KST)
            date, ts = dtm.date().isoformat(), dtm.isoformat(timespec="seconds")
        except Exception:
            date, ts = "", ""
        out.append({"url": tag("link").split("?")[0], "title": tag("title"), "date": date, "ts": ts,
                    "category": tag("category"), "description": blurb(tag("description"))})
    return out


# 2026-12-19(대표 지시·Codex 승인): 참고 문단이 "(본문 링크)"로 본문 링크를 가리키는 글은,
# 그 문단에 확인 날짜가 있고 본문에 아래 공식 기관 주소 링크가 1개 이상 있을 때 출처를 인정한다.
OFFICIAL_HOSTS = {"help.sell.smartstore.naver.com", "smartplace.naver.com", "help.naver.com", "searchad.naver.com",
                  "support.google.com", "developers.google.com"}


def official_host(h):
    h = (h or "").lower().rstrip(".")
    return h == "go.kr" or h.endswith(".go.kr") or h in OFFICIAL_HOSTS


def body_link_source_ok(raw, k):
    if k < 0:
        return False
    end = raw.find("</p>", k)
    para = text_of(raw[k:end if end > k else k + 1500])
    if "본문 링크" not in para or not re.search(r"\d{4}-\d{2}-\d{2}\s*확인", para):
        return False
    links = re.findall(r"""href=["'](https://[^"'\s>]+)["']""", raw)
    return any(official_host(urllib.parse.urlparse(h).hostname) for h in links)


def check_public(url, staff):
    """직원 글 공개 화면 재검증. (통과여부, 사유) — 읽기 실패는 (None, 사유)."""
    try:
        x = get(url)
    except urllib.error.HTTPError as ex:
        if ex.code in (404, 410):
            return False, f"글이 삭제됨({ex.code})"
        return None, f"공개 화면 읽기 실패: {ex.code}"
    except Exception as ex:
        return None, f"공개 화면 읽기 실패: {str(ex)[:60]}"
    i = x.find("RH_STAFF_DISCLOSURE")
    a = x.find('id="article-view"')
    b = x.find("RH_AUTHOR_CTA_START")
    body = text_of(x[a:b]) if a >= 0 and b > a else ""
    catm = re.search(r'<p class="category">(.*?)</p>', x, re.S)
    cat = CAT_KEY.get(text_of(catm.group(1)) if catm else "")
    reasons = []
    disc = x[i:i + 1500] if i >= 0 else ""
    if i < 0 or "라이징힐즈" not in disc or staff["name"] not in disc:
        reasons.append("소속 표시 없음")
    if b < 0 or staff["name"] not in x[b:b + 4000]:
        reasons.append("작성자 상자 없음")
    if cat not in FIELD_CATS.get(staff.get("field"), set()):
        reasons.append("분야 밖 카테고리")
    if len(body) < 1500:
        reasons.append("본문 짧음")
    # 공식 출처: 본문 '참고:' 뒤에 외부(직원 블로그·티스토리 밖) https 링크가 1개 이상
    raw = x[a:b] if a >= 0 and b > a else ""
    k = raw.rfind("참고:")
    blog_host = urllib.parse.urlparse(url).hostname or ""
    srcs = [h for h in re.findall(r'href="(https://[^"]+)"', raw[k:k + 3000])] if k >= 0 else []
    if not [h for h in srcs if (urllib.parse.urlparse(h).hostname or "") not in (blog_host,) and not (urllib.parse.urlparse(h).hostname or "").endswith("tistory.com")] \
            and not body_link_source_ok(raw, k):
        reasons.append("공식 출처 링크 없음")
    if FORBIDDEN.search(body):
        reasons.append("금지 표현: " + FORBIDDEN.search(body).group(0))
    return (not reasons), ", ".join(reasons)


def shown_text_ok(it):
    """홈페이지 카드에 그대로 보이는 제목·소개 문구 검사."""
    m = FORBIDDEN.search((it.get("title") or "") + " " + (it.get("description") or ""))
    return (False, "카드 문구 금지 표현: " + m.group(0)) if m else (True, "")


def jdump(v):
    return json.dumps(v, ensure_ascii=False, indent=1)


def save_if_changed(path, value):
    new = jdump(value)
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    if new != old:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8", newline="\n")
        return True
    return False


def main():
    ch = json.loads(CH.read_text(encoding="utf-8"))
    block = set(ch.get("block_urls") or [])
    company = {p["url"]: p for p in (json.loads(COMPANY.read_text(encoding="utf-8")) if COMPANY.exists() else [])}
    team_old = {p["url"]: p for p in (json.loads(TEAM.read_text(encoding="utf-8")) if TEAM.exists() else [])}
    for p in list(company.values()) + list(team_old.values()):   # 예전에 덜 풀린 제목(&middot; 등) 정리
        if p.get("title"):
            p["title"] = unescape_all(p["title"])
    today = datetime.datetime.now(KST).date().isoformat()
    failures, status = [], []
    feeds = [(c, None) for c in ch.get("company", [])] + [(s, s) for s in ch.get("staff", []) if s.get("active")]
    team = {}
    for src, staff in feeds:
        rss = src.get("rss") or (src.get("tistory", "").rstrip("/") + "/rss" if src.get("tistory") else "")
        name = src.get("name")
        try:
            items = read_rss(rss)
        except Exception as ex:
            failures.append(f"{name}: RSS 읽기 실패")
            if staff:   # 못 읽은 직원은 기존 게재 유지(단 차단 목록은 제외)
                team.update({u: p for u, p in team_old.items()
                             if p.get("slug") == staff["slug"] and u not in block and shown_text_ok(p)[0]})
                status.append(f"{name}: 확인 불가(RSS 실패)")
            continue
        host = re.sub(r"^https?://", "", (src.get("home") or src.get("tistory") or "")).strip("/").split("/")[0]
        posted_today = False
        for it in items:
            if host and re.sub(r"^https?://", "", it["url"]).split("/")[0] != host:
                continue
            company[it["url"]] = {**company.get(it["url"], {}), "url": it["url"], "title": it["title"], "date": it["date"],
                                  "author": name, "channel": src.get("id") or staff.get("slug"),
                                  "description": it["description"]}
            if not staff:
                continue
            posted_today |= it["date"] == today
            if it["url"] in block:
                continue
            ok, why = shown_text_ok(it)
            if ok:
                ok, why = check_public(it["url"], staff)
            if ok is None and it["url"] in team_old and shown_text_ok(team_old[it["url"]])[0]:
                team[it["url"]] = team_old[it["url"]]
            elif ok:
                team[it["url"]] = {"url": it["url"], "title": it["title"], "date": it["date"], "ts": it["ts"],
                                   "category": CAT_KEY.get(it["category"]), "description": it["description"],
                                   "slug": staff["slug"], "name": staff["name"], "title_role": staff.get("title", "")}
            elif ok is False:
                failures.append(f"{name} 글 미게재({why}): {it['url']}")
        if staff:
            # RSS 는 최근 글만 보여 준다 → RSS 밖으로 밀린 예전 게재 글은 유지(2026-12-09 Codex 지적: 누락 방지).
            # 단 차단 목록·카드 문구 검사는 다시 적용하고, --full(매일 12:30 실행)일 때는 공개 화면을 다시 읽어
            # 확실히 실패(삭제 404·검사 탈락)한 글만 내린다.
            seen_urls = {it["url"] for it in items}
            for u, p in team_old.items():
                if p.get("slug") != staff["slug"] or u in seen_urls or u in block or u in team or not shown_text_ok(p)[0]:
                    continue
                if "--full" in sys.argv:
                    ok, why = check_public(u, staff)
                    if ok is False:
                        failures.append(f"{name} 예전 글 내림({why}): {u}")
                        continue
                team[u] = p
            status.append(f"{name}: {'오늘 발행 ✓' if posted_today else '오늘 발행 없음'}")
    company_list = sorted(company.values(), key=lambda p: (p.get("date") or "", p["url"]), reverse=True)
    team_list = sorted(team.values(), key=lambda p: (p.get("date") or "", p.get("ts") or "", p["url"]), reverse=True)   # 같은 날은 발행 시각순
    public_channels = {"company": [{k: c.get(k) for k in ("id", "name", "type", "home", "rss")} for c in ch.get("company", [])],
                       "staff": [{"slug": s["slug"], "name": s["name"], "title": s.get("title"), "field": s.get("field"),
                                  "home": s.get("tistory"), "rss": s.get("tistory", "").rstrip("/") + "/rss",
                                  "brunch": s.get("brunch") or ""} for s in ch.get("staff", []) if s.get("active")]}
    changed = False
    changed |= save_if_changed(COMPANY, company_list)
    changed |= save_if_changed(TEAM, team_list)
    changed |= save_if_changed(DIST / "channels.json", public_channels)
    changed |= save_if_changed(DIST / "company-posts.json", [{k: p.get(k) for k in ("url", "title", "date", "author", "channel", "description")} for p in company_list])
    for f in failures:
        print("!", f)
    for s in status:
        print("·", s)
    print(("changed" if changed else "unchanged") + (" (일부 읽기 실패 — 해당 채널은 기존 유지)" if failures else ""),
          f"전체 {len(company_list)}편 / 홈페이지 게재 직원 글 {len(team_list)}편")


if __name__ == "__main__":
    main()
