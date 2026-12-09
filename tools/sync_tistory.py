"""티스토리 최신 글 목록을 홈페이지용 데이터로 저장한다.

usage: python tools/sync_tistory.py
- https://risinghills.tistory.com/rss 를 읽어 content/tistory_posts.json 에 최근 글(최대 30편)을 저장한다.
- RSS를 못 읽거나 글이 0편이면 기존 파일을 그대로 둔다(빈 목록으로 덮어쓰지 않음).
- 본문은 복제하지 않는다. 제목·주소·분야·날짜·짧은 소개(첫 문단 110자 내외)만 저장한다.
- 출력: changed / unchanged / kept(실패 시 기존 유지)
"""
import json, re, html, pathlib, urllib.request, email.utils, sys, datetime
KST = datetime.timezone(datetime.timedelta(hours=9))

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "content" / "tistory_posts.json"
RSS = "https://risinghills.tistory.com/rss"
CAT_KEY = {"플레이스 마케팅": "place", "스마트스토어 마케팅": "smartstore", "병의원 마케팅": "medical", "GEO·AI 검색 마케팅": "geo"}


def text_of(fragment):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def blurb(desc_html):
    # 첫 문단(검색 설명 문단)을 우선 쓰고, 없으면 본문 앞부분. '3줄 요약' 머리말은 뺀다.
    for p in re.findall(r"<p[^>]*>(.*?)</p>", desc_html, re.S):
        t = text_of(p)
        if len(t) >= 40 and t != "3줄 요약":
            break
    else:
        t = text_of(desc_html)
    t = re.sub(r"^3줄 요약\s*", "", t)
    return (t[:110].rstrip() + "…") if len(t) > 112 else t


def main():
    try:
        req = urllib.request.Request(RSS, headers={"User-Agent": "Mozilla/5.0 (risinghills site build)"})
        x = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    except Exception as ex:
        print("kept (RSS 읽기 실패:", str(ex)[:80], ")")
        return
    posts = []
    for item in re.findall(r"<item>(.*?)</item>", x, re.S):
        def tag(name):
            m = re.search(rf"<{name}>(.*?)</{name}>", item, re.S)
            v = m.group(1).strip() if m else ""
            v = re.sub(r"^<!\[CDATA\[|\]\]>$", "", v)
            if name == "description":
                return html.unescape(v)
            for _ in range(3):   # 티스토리 RSS 제목은 '&amp;middot;'처럼 두 번 변환돼 옴
                u = html.unescape(v)
                if u == v:
                    break
                v = u
            return v
        url = tag("link")
        cat = tag("category")
        if not re.fullmatch(r"https://risinghills\.tistory\.com/\d+", url) or cat not in CAT_KEY:
            continue
        try:
            dtm = email.utils.parsedate_to_datetime(tag("pubDate")).astimezone(KST)
            date, ts = dtm.date().isoformat(), dtm.isoformat(timespec="seconds")
        except Exception:
            date, ts = "", ""
        posts.append({"url": url, "title": tag("title"), "category": CAT_KEY[cat], "date": date, "ts": ts,
                      "description": blurb(tag("description"))})
    if not posts:
        print("kept (RSS에 글 없음)")
        return
    posts.sort(key=lambda p: (p["date"], int(p["url"].rsplit("/", 1)[1])), reverse=True)
    posts = posts[:30]
    new = json.dumps(posts, ensure_ascii=False, indent=1)
    old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    if new == old:
        print("unchanged", len(posts))
        return
    OUT.write_text(new, encoding="utf-8")
    print("changed", len(posts))


if __name__ == "__main__":
    main()
