# -*- coding: utf-8 -*-
"""라이징힐즈 홈페이지 하위 페이지 생성기.

content/ 아래 마크다운(앞머리 YAML)을 읽어 dist/ 에 정적 HTML을 만든다.
- content/insights/*.md  -> dist/insights/<slug>/index.html (+ 목록, 분야별 목록)
- content/pages/*.md     -> dist/<path>/index.html (서비스·사례·소개 페이지)
- dist/sitemap.xml 전체 갱신
실행: python tools/build_pages.py
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys

import markdown
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
CONTENT = ROOT / "content"
SITE = "https://www.risinghills.co.kr"
ORG_ID = SITE + "/#organization"
PERSON_ID = SITE + "/about/#kim-sumin"

CATS = {
    "place": {"name": "플레이스 마케팅", "short": "PLACE", "service": "/services/place/"},
    "smartstore": {"name": "스마트스토어 마케팅", "short": "STORE", "service": "/services/smartstore/"},
    "medical": {"name": "병의원 마케팅", "short": "MEDICAL", "service": "/services/medical/"},
    "geo": {"name": "GEO·AI 검색 마케팅", "short": "GEO", "service": "/services/geo/"},
}

NAV = [
    ("/about/", "ABOUT"),
    ("/services/", "SERVICES"),
    ("/cases/", "CASES"),
    ("/insights/", "INSIGHTS"),
    ("/#contact", "CONTACT"),
]

MD = markdown.Markdown(extensions=["tables", "fenced_code", "attr_list", "sane_lists", "toc"],
                       extension_configs={"toc": {"permalink": False}})

e = html.escape


def load(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        sys.exit(f"앞머리 없음: {path}")
    meta = yaml.safe_load(m.group(1)) or {}
    meta["_body"] = m.group(2)
    meta["_src"] = path
    return meta


def md(text):
    MD.reset()
    return MD.convert(text or "")


def head(title, desc, path, jsonld, og_type="website", extra=""):
    url = SITE + path
    ld = "\n".join(
        f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in jsonld
    )
    return f"""<!doctype html>
<html lang="ko">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta name="theme-color" content="#0b0d0c" />
    <title>{e(title)}</title>
    <meta name="description" content="{e(desc)}" />
    <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1" />
    <link rel="canonical" href="{url}" />
    <meta property="og:type" content="{og_type}" />
    <meta property="og:site_name" content="라이징힐즈 RISING HILLS" />
    <meta property="og:title" content="{e(title)}" />
    <meta property="og:description" content="{e(desc)}" />
    <meta property="og:url" content="{url}" />
    <meta property="og:image" content="{SITE}/assets/og-default.png" />
    <meta property="og:locale" content="ko_KR" />
    <link rel="icon" type="image/png" href="/assets/rising-hills-seal.png" />
    <link rel="apple-touch-icon" href="/assets/rising-hills-seal.png" />
    <link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin />
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" />
    <link rel="stylesheet" href="/assets/pages.css" />
    {extra}
    {ld}
  </head>
  <body class="sub">
"""


def header(active=""):
    links = "".join(
        f'<a href="{h}"{" aria-current=\"page\"" if active == h else ""}>{t}</a>' for h, t in NAV
    )
    return f"""    <header class="sub-header">
      <a class="brand-name" href="/">라이징힐즈 <span class="brand-separator">I</span> RISING HILLS</a>
      <nav aria-label="주요 메뉴">{links}</nav>
      <a class="header-cta" href="/#contact">무료 진단 문의</a>
    </header>
"""


FOOTER = """    <footer class="sub-footer">
      <div class="footer-cols">
        <div>
          <p class="footer-name">RISING HILLS</p>
          <p class="footer-cat">PLACE · STORE · MEDICAL BRANDING · GEO</p>
        </div>
        <div class="footer-links">
          <a href="/services/place/">플레이스 마케팅</a>
          <a href="/services/smartstore/">스마트스토어 마케팅</a>
          <a href="/services/medical/">병의원 마케팅</a>
          <a href="/services/geo/">GEO·AI 검색 마케팅</a>
          <a href="/insights/">칼럼</a>
          <a href="/about/">회사 소개</a>
        </div>
        <div class="footer-links">
          <a href="https://blog.naver.com/rising_hills" rel="noopener">네이버 블로그</a>
          <a href="https://risinghills.tistory.com/" rel="noopener">티스토리</a>
          <a href="https://pf.kakao.com/_vVGJn" rel="noopener">카카오톡 채널</a>
        </div>
      </div>
      <div class="footer-business">
        <span>상호 : 라이징힐즈</span><span>대표자 : 김수민</span><span>사업자번호 : 499-29-01739</span>
        <a href="mailto:eskimoi1227@gmail.com">이메일 : eskimoi1227@gmail.com</a>
        <a href="tel:01058330221">연락처 : 010-5833-0221</a>
      </div>
      <p class="footer-copyright">© 2026 RISING HILLS. ALL RIGHTS RESERVED.</p>
    </footer>
  </body>
</html>
"""


def breadcrumb_ld(items):
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + p} for i, (n, p) in enumerate(items)
        ],
    }


def crumbs_html(items):
    parts = []
    for i, (n, p) in enumerate(items):
        if i == len(items) - 1:
            parts.append(f"<span aria-current=\"page\">{e(n)}</span>")
        else:
            parts.append(f'<a href="{p}">{e(n)}</a>')
    return '<nav class="crumbs" aria-label="현재 위치">' + '<span class="sep">/</span>'.join(parts) + "</nav>"


def fmt_date(d):
    if isinstance(d, str):
        d = dt.date.fromisoformat(d)
    return d.strftime("%Y.%m.%d")


def iso(d):
    return d if isinstance(d, str) else d.isoformat()


def author_box():
    return """<aside class="author-box">
  <span class="author-badge" aria-hidden="true">RH</span>
  <div>
    <p class="author-name">김수민 <span>라이징힐즈 대표</span></p>
    <p>네이버 플레이스·스마트스토어 검색 노출과 병의원 검색 마케팅을 직접 실행하고, 측정일이 적힌 노출 기록으로 보고합니다. 이 글은 실제 운영 기록과 공식 공지를 바탕으로 썼습니다.</p>
    <a href="/about/">회사 소개 보기 →</a>
  </div>
</aside>"""


def cta_box(cat=None):
    svc = CATS.get(cat, {}).get("service", "/services/")
    return f"""<section class="cta-box">
  <p class="cta-kicker">FREE DIAGNOSIS</p>
  <h2>우리 매장·상품·병원이 지금 검색에서 어디에 있는지부터 확인해 보세요</h2>
  <p>현재 순위, 경쟁 상황, 놓치고 있는 설정을 무료로 진단해 드립니다. 상담에서 무리한 약속은 하지 않습니다.</p>
  <div class="cta-actions">
    <a class="btn-red" href="/#contact">무료 진단 문의</a>
    <a class="btn-line" href="https://pf.kakao.com/_vVGJn" rel="noopener">카카오톡 상담</a>
    <a class="btn-line" href="{svc}">서비스 자세히 보기</a>
  </div>
</section>"""


def faq_html(faq):
    if not faq:
        return ""
    items = "".join(
        f"<details><summary>{e(q['q'])}</summary><div>{md(q['a'])}</div></details>" for q in faq
    )
    return f'<section class="faq-block"><h2 id="faq">자주 묻는 질문</h2>{items}</section>'


def article_page(a, all_posts, tposts=()):
    cat = CATS[a["category"]]
    path = f"/insights/{a['slug']}/"
    items = [("홈", "/"), ("칼럼", "/insights/"), (a["title"], path)]
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": a["title"],
            "description": a["description"],
            "datePublished": iso(a["date"]),
            "dateModified": iso(a.get("updated", a["date"])),
            "inLanguage": "ko-KR",
            "mainEntityOfPage": SITE + path,
            "author": {"@type": "Person", "@id": PERSON_ID, "name": "김수민", "jobTitle": "대표", "url": SITE + "/about/"},
            "publisher": {"@id": ORG_ID},
            "about": cat["name"],
            "image": SITE + "/assets/og-default.png",
        },
        breadcrumb_ld(items),
    ]
    summary = "".join(f"<li>{e(s)}</li>" for s in a.get("summary", []))
    sources = a.get("sources") or []
    src_html = ""
    if sources:
        src_html = '<section class="sources"><h2>참고 자료</h2><ul>' + "".join(
            f'<li><a href="{e(s["url"])}" rel="noopener">{e(s["title"])}</a>{(" · 확인일 " + e(str(s["checked"]))) if s.get("checked") else ""}</li>'
            for s in sources
        ) + "</ul></section>"
    related = [p for p in all_posts if p["category"] == a["category"] and p["slug"] != a["slug"]][:3]
    rel_html = ""
    if related:
        rel_html = '<section class="related"><h2>같은 분야 칼럼</h2><div class="card-grid">' + "".join(
            card(p) for p in related) + "</div></section>"
    body = md(a["_body"])
    upd = a.get("updated")
    dates = f"작성 {fmt_date(a['date'])}" + (f" · 수정 {fmt_date(upd)}" if upd and upd != a["date"] else "")
    out = head(f"{a['title']} | 라이징힐즈 칼럼", a["description"], path, ld, og_type="article")
    out += header("/insights/")
    out += f"""    <main class="article-wrap">
      {crumbs_html(items)}
      <article class="article">
        <p class="kicker"><a href="/insights/?cat={a['category']}">{cat['short']} · {e(cat['name'])}</a></p>
        <h1>{e(a['title'])}</h1>
        <p class="byline">글 김수민(라이징힐즈 대표) · {dates}</p>
        {('<section class="tldr"><p class="tldr-title">3줄 요약</p><ol>' + summary + '</ol></section>') if summary else ''}
        <div class="prose">{body}</div>
        {faq_html(a.get('faq'))}
        {src_html}
        {author_box()}
      </article>
      {cta_box(a['category'])}
      {rel_html}
      {tistory_section(tposts, a['category'], 3, "같은 분야 티스토리 칼럼")}
    </main>
"""
    out += FOOTER
    if a.get("faq"):
        pass  # FAQ 구조화 데이터는 2026-05 이후 검색 확장 표시가 없어 생략(본문에는 유지)
    return out


def card(p):
    cat = CATS[p["category"]]
    return f"""<a class="card" data-cat="{p['category']}" href="/insights/{p['slug']}/">
  <span class="card-cat">{cat['short']}</span>
  <h3>{e(p['title'])}</h3>
  <p>{e(p['description'])}</p>
  <span class="card-date">{fmt_date(p['date'])}</span>
</a>"""


def load_tistory():
    f = CONTENT / "tistory_posts.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    except Exception:
        return []


def tistory_section(tposts, cat_key=None, limit=6, title="티스토리 칼럼 최신 글"):
    """티스토리 개별 글로 가는 일반 HTML 링크(본문 복제 없음)."""
    items = [t for t in tposts if not cat_key or t["category"] == cat_key][:limit]
    if not items:
        return ""
    cards = "".join(f"""<a class="card" href="{e(t['url'])}" rel="noopener">
  <span class="card-cat">{CATS[t['category']]['short']} · TISTORY</span>
  <h3>{e(t['title'])}</h3>
  <p>{e(t['description'])}</p>
  <span class="card-date">{fmt_date(t['date']) if t.get('date') else ''}</span>
</a>""" for t in items)
    more = '<p class="more-link"><a href="https://risinghills.tistory.com/" rel="noopener">티스토리 칼럼 전체 보기 →</a></p>'
    return f'<section class="related tistory-posts"><h2>{e(title)}</h2><div class="card-grid">{cards}</div>{more}</section>'


def list_page(posts, cat_key=None, tposts=()):
    if cat_key:
        cat = CATS[cat_key]
        path = f"/insights/topic/{cat_key}/"
        title = f"{cat['name']} 칼럼 | 라이징힐즈"
        h1 = f"{cat['name']} 칼럼"
        desc = f"라이징힐즈 대표 김수민이 실제 운영 기록과 공식 자료로 정리한 {cat['name']} 칼럼 모음입니다."
        items = [("홈", "/"), ("칼럼", "/insights/"), (cat["name"], path)]
        posts = [p for p in posts if p["category"] == cat_key]
    else:
        path = "/insights/"
        title = "마케팅 칼럼 | 플레이스·스마트스토어·병의원·GEO | 라이징힐즈"
        h1 = "INSIGHTS"
        desc = "플레이스 상위노출, 스마트스토어 상위노출, 병원 마케팅, GEO·AI 검색 마케팅을 실제 운영 기록과 공식 자료로 설명하는 라이징힐즈 칼럼입니다."
        items = [("홈", "/"), ("칼럼", path)]
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": h1,
            "description": desc,
            "url": SITE + path,
            "publisher": {"@id": ORG_ID},
            "hasPart": [{"@type": "Article", "headline": p["title"], "url": f"{SITE}/insights/{p['slug']}/"} for p in posts],
        },
        breadcrumb_ld(items),
    ]
    chips = ['<button type="button" class="chip on" data-cat="all">전체</button>'] + [
        f'<button type="button" class="chip" data-cat="{k}">{e(v["name"])}</button>' for k, v in CATS.items()
    ]
    cards = "".join(card(p) for p in posts) or '<p class="empty">곧 첫 칼럼이 올라옵니다.</p>'
    out = head(title, desc, path, ld)
    out += header("/insights/")
    out += f"""    <main class="list-wrap">
      {crumbs_html(items)}
      <section class="list-hero">
        <p class="kicker">RISING HILLS INSIGHTS</p>
        <h1>{e(h1)}</h1>
        <p>{e(desc)}</p>
      </section>
      <nav class="chips" aria-label="분야">{''.join(chips)}</nav>
      <div class="card-grid" id="post-list">{cards}</div>
      {tistory_section(tposts, cat_key)}
      {cta_box(cat_key)}
    </main>
    <script>
      (function () {{
        var chips = document.querySelectorAll('.chips .chip');
        function show(cat) {{
          chips.forEach(function (c) {{ c.classList.toggle('on', c.dataset.cat === cat); }});
          document.querySelectorAll('#post-list .card').forEach(function (el) {{
            el.hidden = !(cat === 'all' || el.dataset.cat === cat);
          }});
        }}
        chips.forEach(function (c) {{ c.addEventListener('click', function () {{ show(c.dataset.cat); history.replaceState(null, '', c.dataset.cat === 'all' ? location.pathname : '?cat=' + c.dataset.cat); }}); }});
        var q = new URLSearchParams(location.search).get('cat');
        if (q && document.querySelector('.chips .chip[data-cat="' + q + '"]')) show(q);
      }})();
    </script>
"""
    return out + FOOTER


def plain_page(pg, posts):
    path = pg["path"]
    items = pg.get("crumbs") or [("홈", "/"), (pg["nav_title"], path)]
    items = [tuple(x) for x in items]
    ld = list(pg.get("jsonld") or [])
    if pg.get("service_name"):
        ld.append({
            "@context": "https://schema.org",
            "@type": "Service",
            "name": pg["service_name"],
            "serviceType": pg.get("service_type", pg["service_name"]),
            "description": pg["description"],
            "provider": {"@id": ORG_ID},
            "areaServed": {"@type": "Country", "name": "대한민국"},
            "url": SITE + path,
        })
    ld.append(breadcrumb_ld(items))
    related = ""
    if pg.get("category"):
        rel = [p for p in posts if p["category"] == pg["category"]][:3]
        if rel:
            related = '<section class="related"><h2>관련 칼럼</h2><div class="card-grid">' + "".join(card(p) for p in rel) + "</div></section>"
    out = head(pg["title"], pg["description"], path, ld)
    out += header(pg.get("nav_active", ""))
    out += f"""    <main class="article-wrap page-{e(pg.get('layout', 'plain'))}">
      {crumbs_html(items)}
      <article class="article">
        {('<p class="kicker">' + e(pg['kicker']) + '</p>') if pg.get('kicker') else ''}
        <h1>{e(pg['h1'])}</h1>
        {('<p class="lead">' + e(pg['lead']) + '</p>') if pg.get('lead') else ''}
        <div class="prose">{md(pg['_body'])}</div>
        {faq_html(pg.get('faq'))}
      </article>
      {cta_box(pg.get('category'))}
      {related}
    </main>
"""
    return out + FOOTER


def write(path, text):
    f = DIST / path.strip("/") / "index.html" if not path.endswith(".html") else DIST / path.strip("/")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8", newline="\n")
    return f


def main():
    posts = [load(p) for p in sorted((CONTENT / "insights").glob("*.md"))]
    posts = [p for p in posts if not p.get("draft")]
    tposts = load_tistory()
    for p in posts:
        assert p["category"] in CATS, p["_src"]
    posts.sort(key=lambda p: (iso(p["date"]), p["slug"]), reverse=True)
    pages = [load(p) for p in sorted((CONTENT / "pages").glob("*.md"))]

    urls = [("/", dt.date.today().isoformat())]
    for p in posts:
        write(f"/insights/{p['slug']}/", article_page(p, posts, tposts))
        urls.append((f"/insights/{p['slug']}/", iso(p.get("updated", p["date"]))))
    write("/insights/", list_page(posts, tposts=tposts))
    urls.append(("/insights/", dt.date.today().isoformat()))
    for pg in pages:
        write(pg["path"], plain_page(pg, posts))
        urls.append((pg["path"], iso(pg.get("updated") or pg.get("date") or dt.date.today())))

    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u, d in urls:
        sm.append(f"  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>")
    sm.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(sm) + "\n", encoding="utf-8", newline="\n")

    # 홈 화면 '최신 칼럼' 섹션 갱신 (표시용 주석 사이를 교체)
    idx = DIST / "index.html"
    s = idx.read_text(encoding="utf-8")
    latest = "".join(card(p) for p in posts[:3]) or '<p class="empty">곧 첫 칼럼이 올라옵니다.</p>'
    s2 = re.sub(r"(<!-- LATEST_INSIGHTS_START -->).*?(<!-- LATEST_INSIGHTS_END -->)",
                lambda m: m.group(1) + latest + m.group(2), s, flags=re.S)
    if s2 != s:
        idx.write_text(s2, encoding="utf-8", newline="\n")
    print(f"칼럼 {len(posts)}편, 일반 페이지 {len(pages)}개, 사이트맵 {len(urls)}개 주소")


if __name__ == "__main__":
    main()
