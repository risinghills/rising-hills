"""라이징힐즈 네이버 블로그(대표·직원) 최신 글 목록을 홈페이지용 데이터로 저장한다.

usage: python tools/sync_naver.py
읽는 것: content/channels.json 의 naver_blogs (대표만 수정. id 가 빈 칸이면 '블로그 개설 예정'으로 칸만 보임)
만드는 것: content/naver_posts.json — 블로그별 최근 20편(제목·주소·날짜·분류·첫 문단 110자, 본문 복제 없음)
- 주소가 https://blog.naver.com/{id}/숫자 인 글만 받고 추적 파라미터(?fromRss…)는 뗀다.
- 카드에 그대로 보이는 제목·소개에 금지 표현(보장·100%·무조건 등)이 있으면 그 글은 싣지 않는다.
- 한 블로그 RSS 를 못 읽으면 그 블로그는 기존 목록을 그대로 둔다(빈 목록으로 덮어쓰지 않음).
- 직원 PC 의 회사 전체 중복 검사 데이터(company-posts.json)는 건드리지 않는다.
출력 마지막 줄: changed / unchanged (+ 읽기 실패 블로그)
"""
import json, re, html, pathlib, urllib.request, email.utils, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
CH = CONTENT / "channels.json"
OUT = CONTENT / "naver_posts.json"
KST = datetime.timezone(datetime.timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (risinghills site build)"}
PER_BLOG = 20
# 네이버 블로그 카테고리 → 홈페이지 분야(공백은 \xa0 로 올 수 있어 정리 후 비교)
CAT_KEY = {"네이버 플레이스": "place", "자영업 마케팅": "place", "플레이스 마케팅": "place",
           "스마트스토어": "smartstore", "스마트스토어 마케팅": "smartstore",
           "병의원 마케팅": "medical", "GEO · AI 검색": "geo", "GEO·AI 검색": "geo", "GEO·AI 검색 마케팅": "geo"}
# sync_channels.py 와 같은 기준("보장하지 않습니다"처럼 부정하는 문장은 통과)
NEG = r"(?!\s*(?:은|는|을|를|이|가)?\s*(?:없|하지|않|불가|금지|아님|못|어렵))"
FORBIDDEN = re.compile(r"(순위\s*보장" + NEG + r"|1위\s*보장" + NEG + r"|100\s*%|무조건|완벽\s*보장" + NEG + r"|부작용\s*없)")


def norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


def text_of(fragment):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return norm(html.unescape(t))


def unescape_all(v):
    for _ in range(3):
        u = html.unescape(v)
        if u == v:
            break
        v = u
    return v


def blurb(desc):
    t = text_of(desc)
    return (t[:110].rstrip() + "…") if len(t) > 112 else t


def read_blog(bid, excluded=None):
    """블로그 RSS → 게재할 글 목록. 금지 표현으로 뺀 글은 excluded 리스트(주어지면)에 (글, 사유)로 담는다.
    RSS 자체를 못 읽거나 글이 0편이면 예외(=조회 실패). 정상 수집 후 모두 제외된 경우는 빈 목록(실패 아님)."""
    req = urllib.request.Request(f"https://rss.blog.naver.com/{bid}.xml", headers=UA)
    x = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    out, total = [], 0
    for item in re.findall(r"<item>(.*?)</item>", x, re.S):
        def tag(name):
            m = re.search(rf"<{name}>(.*?)</{name}>", item, re.S)
            v = m.group(1).strip() if m else ""
            v = re.sub(r"^<!\[CDATA\[|\]\]>$", "", v)
            return html.unescape(v) if name == "description" else norm(unescape_all(v))
        m = re.match(rf"https://blog\.naver\.com/{re.escape(bid)}/(\d+)", tag("link"))
        if not m:
            continue
        total += 1
        try:
            dtm = email.utils.parsedate_to_datetime(tag("pubDate")).astimezone(KST)
            date, ts = dtm.date().isoformat(), dtm.isoformat(timespec="seconds")
        except Exception:
            date, ts = "", ""
        it = {"url": f"https://blog.naver.com/{bid}/{m.group(1)}", "title": tag("title"), "date": date, "ts": ts,
              "category": CAT_KEY.get(norm(tag("category"))), "description": blurb(tag("description")), "blog": bid}
        bad = FORBIDDEN.search(it["title"] + " " + it["description"])
        if bad:
            print("! 카드 문구 금지 표현으로 제외:", it["url"])
            if excluded is not None:
                excluded.append((it, "카드 문구 금지 표현: " + bad.group(0)))
            continue
        out.append(it)
    if not total:
        raise RuntimeError("RSS에 글 없음")
    out.sort(key=lambda p: (p["ts"], int(p["url"].rsplit("/", 1)[1])), reverse=True)
    return out[:PER_BLOG]


def main():
    ch = json.loads(CH.read_text(encoding="utf-8"))
    blogs = [b for b in ch.get("naver_blogs", []) if b.get("id")]
    try:
        old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    except Exception:
        old = []
    posts, failed = [], []
    for b in blogs:
        try:
            items = read_blog(b["id"])
        except Exception as ex:
            failed.append(b["name"])
            print("!", b["name"], "RSS 읽기 실패(기존 유지):", str(ex)[:80])
            items = [p for p in old if p.get("blog") == b["id"]]
        for it in items:
            posts.append({**it, "name": b["name"], "role": b.get("role", "")})
    posts.sort(key=lambda p: (p.get("ts") or p["date"], p["url"]), reverse=True)   # 같은 날은 발행 시각순
    new = json.dumps(posts, ensure_ascii=False, indent=1)
    cur = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    changed = new != cur
    if changed:
        OUT.write_text(new, encoding="utf-8", newline="\n")
    per = {}
    for p in posts:
        per[p["name"]] = per.get(p["name"], 0) + 1
    print(("changed" if changed else "unchanged"), "네이버 블로그 " + ", ".join(f"{k} {v}편" for k, v in per.items()),
          ("(읽기 실패: " + ", ".join(failed) + ")") if failed else "")


if __name__ == "__main__":
    main()
