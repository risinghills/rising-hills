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
import shutil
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
AUTHOR_ID = SITE + "/about/#shin-dong-hwa"   # 칼럼 글쓴이(대표 결정 2026-12-09): 총괄 이사 신동화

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


# 상단 메뉴의 하위 메뉴(마우스를 올리면 펼침). 페이지 안 탭(sub_tabs)도 같은 목록을 쓴다.
SUBNAV = {
    "/about/": [("/about/", "회사 소개"), ("/team/", "라이징힐즈 팀")],
    "/cases/": [("/cases/", "관리 사례"), ("/cases/reviews/", "광고주 후기")],
}


def sub_tabs(group, current):
    """하위 메뉴가 있는 묶음의 페이지 위쪽 탭(휴대폰에서도 보이도록)."""
    subs = SUBNAV.get(group)
    if not subs:
        return ""
    return '<nav class="sub-tabs" aria-label="하위 메뉴">' + "".join(
        f'<a href="{h}"{" aria-current=\"page\"" if h == current else ""}>{e(t)}</a>' for h, t in subs) + "</nav>"


def nav_links(active=""):
    """active: 지금 페이지 주소. 하위 메뉴가 있으면 실제 페이지 링크에만 aria-current, 위 메뉴는 is-active 표시만."""
    out = []
    for h, t in NAV:
        subs = SUBNAV.get(h)
        if not subs:
            out.append(f'<a href="{h}"{" aria-current=\"page\"" if active == h else ""}>{t}</a>')
            continue
        in_group = active == h or any(sh == active for sh, _ in subs)
        sid = "sub-" + h.strip("/").replace("/", "-")
        items = "".join(f'<a href="{sh}"{" aria-current=\"page\"" if sh == active else ""}>{e(st)}</a>' for sh, st in subs)
        out.append(f'<div class="nav-item"><a href="{h}"{" class=\"is-active\"" if in_group else ""}>{t}</a>'
                   f'<button type="button" class="nav-toggle" aria-expanded="false" aria-controls="{sid}" aria-label="{t} 하위 메뉴">'
                   f'<span aria-hidden="true">▾</span></button><div class="nav-sub" id="{sid}">{items}</div></div>')
    return "".join(out)


# 하위 메뉴 펼침 버튼: 누르면 열고 닫기, Esc·바깥 클릭이면 닫기(키보드 사용자용)
NAV_JS = """<script>(()=>{const items=[...document.querySelectorAll('.nav-item')];
const close=(x,f)=>{x.classList.remove('open');const b=x.querySelector('.nav-toggle');if(b){b.setAttribute('aria-expanded','false');if(f)b.focus();}};
items.forEach(x=>{const b=x.querySelector('.nav-toggle');
b&&b.addEventListener('click',()=>{const o=!x.classList.contains('open');items.forEach(y=>close(y));x.classList.remove('force-closed');if(o){x.classList.add('open');b.setAttribute('aria-expanded','true');}});
x.addEventListener('keydown',ev=>{if(ev.key==='Escape'){const was=x.classList.contains('open');close(x,was);x.classList.add('force-closed');}});
x.addEventListener('mouseleave',()=>x.classList.remove('force-closed'));
x.addEventListener('focusout',ev=>{if(!x.contains(ev.relatedTarget)){close(x);x.classList.remove('force-closed');}});});
document.addEventListener('click',ev=>{items.forEach(x=>{if(!x.contains(ev.target))close(x);});});})();</script>"""


def header(active=""):
    links = nav_links(active)
    return f"""    <header class="sub-header">
      <a class="brand-name" href="/">라이징힐즈 <span class="brand-separator">I</span> RISING HILLS</a>
      <nav aria-label="주요 메뉴">{links}</nav>
      <a class="header-cta" href="/#contact">무료 진단 문의</a>
    </header>
    {NAV_JS}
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


SERIES = {"실무": "실무 칼럼"}   # 2026-12-09 대표 지시: 매일 13:00 홈페이지 '실무 칼럼'(분야 가이드와 구분)


def pub_ts(p):
    """칼럼 공개 시각(ISO, +09:00). 앞머리 published(시간대 포함)가 있으면 그 값, 없으면 날짜."""
    v = p.get("published")
    if v is None:
        return iso(p["date"])
    if isinstance(v, dt.datetime):
        if v.tzinfo is None:
            sys.exit(f"published 에 시간대가 없음: {p.get('_src')}")
        return v.isoformat(timespec="minutes")
    v = str(v)
    t = dt.datetime.fromisoformat(v)
    if t.tzinfo is None:
        sys.exit(f"published 에 시간대가 없음: {p.get('_src')}")
    return t.isoformat(timespec="minutes")


def load_posts(content_dir=None, now=None):
    """공개할 칼럼 목록: draft 제외 + 공개 시각(published)이 아직 안 된 글 제외(조기 공개 차단). 18:00 검수도 이 함수를 쓴다."""
    now = now or dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    out = []
    for f in sorted(((content_dir or CONTENT) / "insights").glob("*.md")):
        p = load(f)
        if p.get("draft"):
            continue
        if p.get("series") is not None and p["series"] not in SERIES:
            sys.exit(f"알 수 없는 series: {f}")
        if p.get("published") is not None and dt.datetime.fromisoformat(pub_ts(p)) > now:
            continue
        out.append(p)
    return out


def series_label(p):
    return SERIES.get(p.get("series"), "")


def author_box():
    return """<aside class="author-box">
  <span class="author-badge" aria-hidden="true">RH</span>
  <div>
    <p class="author-name">라이징힐즈 총괄 이사 신동화 <span>ㅣ Shin Dong Hwa</span></p>
    <p>라이징힐즈 홈페이지 칼럼의 글쓴이입니다. 이 글은 라이징힐즈의 실제 운영 기록과 공식 공지를 바탕으로 썼습니다.</p>
    <a href="/about/">회사 소개 보기 →</a>
  </div>
</aside>"""


def cta_box(cat=None, single=False):
    svc = CATS.get(cat, {}).get("service", "/services/")
    kakao = "" if single else '\n    <a class="btn-line" href="https://pf.kakao.com/_vVGJn" rel="noopener">카카오톡 상담</a>'
    return f"""<section class="cta-box">
  <p class="cta-kicker">FREE DIAGNOSIS</p>
  <h2>우리 매장·상품·병원이 지금 검색에서 어디에 있는지부터 확인해 보세요</h2>
  <p>현재 순위, 경쟁 상황, 놓치고 있는 설정을 무료로 진단해 드립니다. 상담에서 무리한 약속은 하지 않습니다.</p>
  <div class="cta-actions">
    <a class="btn-red" href="/#contact">무료 진단 문의</a>{kakao}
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


def article_page(a, all_posts, tposts=(), team_posts=()):
    cat = CATS[a["category"]]
    path = f"/insights/{a['slug']}/"
    items = [("홈", "/"), ("칼럼", "/insights/"), (a["title"], path)]
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": a["title"],
            "description": a["description"],
            "datePublished": pub_ts(a),
            "dateModified": iso(a.get("updated", a["date"])),
            "inLanguage": "ko-KR",
            "mainEntityOfPage": SITE + path,
            "author": {"@type": "Person", "@id": AUTHOR_ID, "name": "신동화", "alternateName": "Shin Dong Hwa", "jobTitle": "총괄 이사", "url": SITE + "/about/#shin-dong-hwa", "worksFor": {"@id": ORG_ID}},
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
        <p class="kicker"><a href="/insights/?cat={a['category']}">{cat['short']} · {e(cat['name'])}</a>{(' · ' + series_label(a)) if series_label(a) else ''}</p>
        <h1>{e(a['title'])}</h1>
        <p class="byline">글 라이징힐즈 총괄 이사 신동화 ㅣ Shin Dong Hwa · {dates}</p>{'\n        <p class="byline series-note">라이징힐즈의 마케팅 서비스와 계약 검토 기준을 설명하는 실무 칼럼입니다.</p>' if a.get('series') == '실무' else ''}
        {('<section class="tldr"><p class="tldr-title">3줄 요약</p><ol>' + summary + '</ol></section>') if summary else ''}
        <div class="prose">{body}</div>
        {faq_html(a.get('faq'))}
        {src_html}
        {author_box()}
      </article>
      {cta_box(a['category'], single=bool(a.get('series')))}
      {rel_html}
      {tistory_section(tposts, a['category'], 3, "같은 분야 티스토리 칼럼")}
      {team_section(team_posts, a['category'], 3, "같은 분야 팀 칼럼")}
    </main>
"""
    out += FOOTER
    if a.get("faq"):
        pass  # FAQ 구조화 데이터는 2026-05 이후 검색 확장 표시가 없어 생략(본문에는 유지)
    return out


def card(p):
    cat = CATS[p["category"]]
    return f"""<a class="card" data-cat="{p['category']}" href="/insights/{p['slug']}/">
  <span class="card-cat">{cat['short']}{(' · ' + series_label(p)) if series_label(p) else ''}</span>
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


FIELD_NAME = {"place": "플레이스·자영업 마케팅", "smartstore": "스마트스토어 마케팅", "medical_geo": "병의원·GEO 마케팅",
              "all": "플레이스·스마트스토어·병의원·GEO 마케팅"}


def load_team():
    """(게재 직원 목록, 게재 글 목록). 직원 글은 tools/sync_channels.py 가 공개 화면 재검증 후 넣은 것만."""
    try:
        ch = json.loads((CONTENT / "channels.json").read_text(encoding="utf-8"))
        staff = [x for x in ch.get("staff", []) if x.get("active")]
    except Exception:
        staff = []
    try:
        posts = json.loads((CONTENT / "team_posts.json").read_text(encoding="utf-8"))
    except Exception:
        posts = []
    slugs = {x["slug"] for x in staff}
    return staff, [t for t in posts if t.get("slug") in slugs]


def team_card(t):
    short = CATS[t["category"]]["short"] if t.get("category") in CATS else "TEAM"
    return f"""<a class="card" href="{e(t['url'])}" rel="noopener">
  <span class="card-cat">{short} · {e(t['name'])}</span>
  <h3>{e(t['title'])}</h3>
  <p>{e(t['description'])}</p>
  <span class="card-date">{fmt_date(t['date']) if t.get('date') else ''}</span>
</a>"""



def tistory_card(t):
    short = CATS[t["category"]]["short"] if t.get("category") in CATS else "TISTORY"
    return f"""<a class="card" href="{e(t['url'])}" rel="noopener">
  <span class="card-cat">{short} · 신동화 총괄 이사</span>
  <h3>{e(t['title'])}</h3>
  <p>{e(t['description'])}</p>
  <span class="card-date">{fmt_date(t['date']) if t.get('date') else ''}</span>
</a>"""


def home_pick(posts, tposts, team_posts, nposts, limit=12):
    """메인 '최신 칼럼'(2026-12-09 대표 지시: 모든 칼럼) — 홈페이지 칼럼 + 티스토리(신동화·직원) + 네이버 블로그.
    채널(블로그)마다 최신 1편은 보장 + 남은 칸은 최신순(채널당 최대 2편) → 발행 시각 최신순 최대 limit 장. 18:00 검수도 이 함수로 기대 목록을 만든다."""
    rows = [{"url": f"/insights/{p['slug']}/", "title": p["title"], "description": p["description"], "date": iso(p["date"]),
             "ts": pub_ts(p), "category": p["category"], "blog": "home", "name": "신동화", "ch": series_label(p) or "칼럼"} for p in posts]
    # blog 키에 채널을 붙여 구분(류제성은 티스토리 구분값과 네이버 아이디가 같은 'rising-hills')
    rows += [{**t, "ch": "티스토리", "blog": "tistory:" + str(t["blog"])} for t in tistory_all(tposts, team_posts, ())]
    rows += [{**t, "ch": "네이버 블로그", "blog": "naver:" + str(t["blog"])} for t in nposts]
    # 1) 채널마다 최신 1편은 꼭 보이게(홈페이지 칼럼이 밀려 안 보이는 일 방지)  2) 남은 칸은 최신순(채널당 최대 2편)
    cand = naver_pick(rows, None, per_blog=2, limit=10**6)
    key = lambda t: (t.get("ts") or t.get("date") or "", t["url"])
    first, rest, seen = [], [], set()
    for t in cand:
        (rest if t["blog"] in seen else first).append(t)
        seen.add(t["blog"])
    pick = first[:limit]
    pick += rest[:max(0, limit - len(pick))]
    return sorted(pick, key=key, reverse=True)


def home_latest(posts, tposts, team_posts, nposts=(), limit=12):
    out = []
    for t in home_pick(posts, tposts, team_posts, nposts, limit):
        ext = ' rel="noopener"' if t["url"].startswith("http") else ""
        short = CATS[t["category"]]["short"] if t.get("category") in CATS else "COLUMN"
        out.append(f"""<a class="card" href="{e(t['url'])}"{ext}>
  <span class="card-cat">{short} · {e(t['name'])} · {t['ch']}</span>
  <h3>{e(t['title'])}</h3>
  <p>{e(t['description'])}</p>
  <span class="card-date">{fmt_date(t['date']) if t.get('date') else ''}</span>
</a>""")
    return "".join(out)


def team_section(team_posts, cat_key=None, limit=6, title="라이징힐즈 팀 칼럼"):
    """직원 블로그 개별 글 링크(본문 복제 없음). 직원이 없거나 글이 없으면 아무것도 안 그림."""
    items = [t for t in team_posts if not cat_key or t.get("category") == cat_key][:limit]
    if not items:
        return ""
    more = '<p class="more-link"><a href="/team/">라이징힐즈 팀 소개 →</a></p>'
    return f'<section class="related team-posts"><h2>{e(title)}</h2><div class="card-grid">{"".join(team_card(t) for t in items)}</div>{more}</section>'


def load_naver():
    """(블로그 칸 목록, 글 목록). channels.json naver_blogs + tools/sync_naver.py 가 만든 content/naver_posts.json."""
    try:
        blogs = json.loads((CONTENT / "channels.json").read_text(encoding="utf-8")).get("naver_blogs", [])
    except Exception:
        blogs = []
    try:
        posts = json.loads((CONTENT / "naver_posts.json").read_text(encoding="utf-8"))
    except Exception:
        posts = []
    ids = {b["id"] for b in blogs if b.get("id")}
    return blogs, [p for p in posts if p.get("blog") in ids]


def naver_pick(nposts, cat_key=None, per_blog=2, limit=6):
    """칼럼 칸(티스토리·네이버 블로그 공통)에 보일 글: 블로그마다 최신 per_blog 편 → 발행 시각 최신순 최대 limit 장
    (한 블로그가 칸을 독차지하지 않게). 글마다 'blog' 키 필요. 18:00 검수(daily_site_audit.py)도 이 규칙으로 기대 목록을 만든다."""
    pool = [t for t in nposts if not cat_key or t.get("category") == cat_key]
    pool.sort(key=lambda t: (t.get("ts") or t.get("date") or "", t["url"]), reverse=True)   # 같은 날은 발행 시각순
    seen, out = {}, []
    for t in pool:
        if seen.get(t["blog"], 0) < per_blog:
            seen[t["blog"]] = seen.get(t["blog"], 0) + 1
            out.append(t)
    return out[:limit]


def dir_list(entries, aria, kind):
    """칸 아래 바로가기 줄. entries = [(이름, 직함, 주소)] — 주소가 비면 '개설 예정'."""
    lis = "".join(
        f'<li><a href="{e(u)}" rel="noopener"><b>{e(n)}</b> {e(r)} {kind} →</a></li>' if u
        else f'<li class="soon"><b>{e(n)}</b> {e(r)} {kind} <span>개설 예정</span></li>'
        for n, r, u in entries)
    return f'<ul class="blog-dir" aria-label="{e(aria)}">{lis}</ul>'


def tistory_all(tposts, team_posts, staff):
    """신동화 티스토리 + 직원 티스토리를 한 칸용 목록으로(blog 키 = 블로그 구분). 검수도 같은 함수를 쓴다."""
    rows = [{**t, "blog": "ceo", "name": "신동화"} for t in tposts]
    rows += [{**t, "blog": t.get("slug")} for t in team_posts]
    return rows


def tistory_dir(staff):
    """티스토리 바로가기: 신동화 → 직원(channels.json staff 순서: 최훈희·류제성·유경열)."""
    return [("신동화", "총괄 이사", "https://risinghills.tistory.com/")] + \
        [(x["name"], f"{x.get('dept', '')} {x.get('title', '')}".strip(), x.get("tistory", "")) for x in staff]


def tistory_all_section(tposts, team_posts, staff, cat_key=None, title="티스토리 칼럼 최신 글"):
    """/insights/ 티스토리 칸(2026-12-09 대표 지시: 신동화 티스토리 + 팀 칼럼을 한 칸으로, 아래 바로가기 줄)."""
    items = naver_pick(tistory_all(tposts, team_posts, staff), cat_key)
    if cat_key and not items:
        return ""
    cards = "".join(f"""<a class="card" href="{e(t['url'])}" rel="noopener">
  <span class="card-cat">{CATS[t['category']]['short'] if t.get('category') in CATS else 'TISTORY'} · {e(t['name'])} · 티스토리</span>
  <h3>{e(t['title'])}</h3>
  <p>{e(t['description'])}</p>
  <span class="card-date">{fmt_date(t['date']) if t.get('date') else ''}</span>
</a>""" for t in items)
    grid = f'<div class="card-grid">{cards}</div>' if cards else '<p class="empty">곧 첫 칼럼이 올라옵니다.</p>'
    return (f'<section class="related tistory-posts"><h2>{e(title)}</h2>{grid}'
            f'{dir_list(tistory_dir(staff), "라이징힐즈 티스토리 바로가기", "티스토리")}</section>')


def naver_section(blogs, nposts, cat_key=None, title="블로그 칼럼 최신 글"):
    """네이버 블로그 개별 글 링크(본문 복제 없음) + 블로그 바로가기 줄(미개설 블로그는 '개설 예정')."""
    if not blogs:
        return ""
    items = naver_pick(nposts, cat_key)
    if cat_key and not items:
        return ""
    cards = "".join(f"""<a class="card" href="{e(t['url'])}" rel="noopener">
  <span class="card-cat">{CATS[t['category']]['short'] if t.get('category') in CATS else 'BLOG'} · {e(t['name'])} · 네이버 블로그</span>
  <h3>{e(t['title'])}</h3>
  <p>{e(t['description'])}</p>
  <span class="card-date">{fmt_date(t['date']) if t.get('date') else ''}</span>
</a>""" for t in items)
    grid = f'<div class="card-grid">{cards}</div>' if cards else '<p class="empty">곧 첫 블로그 글이 올라옵니다.</p>'
    links = dir_list([(b["name"], b.get("role", ""), b["home"] if b.get("id") and b.get("home") else "") for b in blogs],
                     "라이징힐즈 네이버 블로그 바로가기", "블로그")
    return f'<section class="related naver-posts"><h2>{e(title)}</h2>{grid}{links}</section>'


def role_of(x):
    """'브랜드전략 본부 총괄' 처럼 본부+직함(본부가 없으면 직함만)."""
    return " ".join(v for v in (x.get("dept", ""), x.get("title", "")) if v)


def name_lines(x):
    """(윗줄, 아랫줄) = ('라이징힐즈 브랜드전략 본부', '총괄 최훈희 ㅣ Choi Hun Hee')"""
    top = f"라이징힐즈 {x['dept']}" if x.get("dept") else "라이징힐즈"
    bottom = " ".join(v for v in (x.get("title", ""), x["name"]) if v)
    if x.get("name_en"):
        bottom += f" ㅣ {x['name_en']}"
    return top, bottom


def person_id(x):
    return f"{SITE}/team/{x['slug']}/#person"


def team_pages(staff, team_posts):
    """/team/ 목록과 /team/<slug>/ 직원 소개(ProfilePage + Person). 반환: [(경로, html, 최신일)]
    dist/team/ 은 매번 지우고 새로 만든다(비활성·삭제된 직원 페이지가 남지 않게)."""
    import shutil
    shutil.rmtree(DIST / "team", ignore_errors=True)
    out = []
    if not staff:
        return out
    people = []
    for x in staff:
        mine = [t for t in team_posts if t["slug"] == x["slug"]]
        same = [u for u in (x.get("tistory"), x.get("brunch")) if u]
        person = {"@type": "Person", "@id": person_id(x), "name": x["name"], "jobTitle": role_of(x),
                  "worksFor": {"@id": ORG_ID}, "url": f"{SITE}/team/{x['slug']}/", "sameAs": same,
                  "knowsAbout": [FIELD_NAME.get(x.get("field"), "")]}
        if x.get("name_en"):
            person["alternateName"] = x["name_en"]
        people.append(person)
        path = f"/team/{x['slug']}/"
        items = [("홈", "/"), ("회사 소개", "/about/"), ("라이징힐즈 팀", "/team/"), (x["name"], path)]
        ld = [{"@context": "https://schema.org", "@type": "ProfilePage", "@id": SITE + path, "url": SITE + path, "mainEntity": person},
              breadcrumb_ld(items)]
        top, bottom = name_lines(x)
        name_line = f"라이징힐즈 {role_of(x)} {x['name']}".replace("  ", " ")
        links = "".join(f'<li><a href="{e(u)}" rel="noopener">{e(lbl)}</a></li>' for lbl, u in (("티스토리", x.get("tistory")), ("브런치", x.get("brunch"))) if u)
        cards = "".join(team_card(t) for t in mine[:12]) or '<p class="empty">곧 첫 글이 올라옵니다.</p>'
        desc = f"{name_line} — {FIELD_NAME.get(x.get('field'), '')} 담당. {x.get('bio', '')}".strip()
        html_ = head(f"{name_line} | 라이징힐즈 팀", desc[:150], path, ld, og_type="profile") + header("/about/")
        html_ += f"""    <main class="article-wrap page-plain">
      {crumbs_html(items)}
      <article class="article">
        <p class="kicker">RISING HILLS TEAM</p>
        <p class="team-dept">{e(top)}</p>
        <h1>{e(bottom)}</h1>
        <p class="lead">{e(FIELD_NAME.get(x.get('field'), ''))} 담당 · 라이징힐즈 소속 직원입니다. {e(x.get('bio', ''))}</p>
        <div class="prose"><p>아래 글은 작성자가 본인 블로그에 쓴 칼럼입니다. 글에서 소개하는 서비스는 작성자가 소속된 라이징힐즈의 서비스입니다.</p><ul>{links}</ul></div>
      </article>
      <section class="related team-posts"><h2>최근 글</h2><div class="card-grid">{cards}</div></section>
      {cta_box()}
    </main>
"""
        out.append((path, html_ + FOOTER, max([t["date"] for t in mine if t.get("date")] or ["2026-12-08"])))
    path = "/team/"
    items = [("홈", "/"), ("회사 소개", "/about/"), ("라이징힐즈 팀", path)]
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "라이징힐즈 팀", "url": SITE + path,
           "publisher": {"@id": ORG_ID}, "hasPart": [{"@type": "ProfilePage", "@id": SITE + f"/team/{x['slug']}/", "url": SITE + f"/team/{x['slug']}/"} for x in staff]}, breadcrumb_ld(items)]
    rows = "".join(f"""<a class="card" href="/team/{e(x['slug'])}/">
  <span class="card-cat">{e(FIELD_NAME.get(x.get('field'), 'TEAM'))}</span>
  <p class="team-dept">{e(name_lines(x)[0])}</p>
  <h3>{e(name_lines(x)[1])}</h3>
  <p>{e(x.get('bio', ''))}</p>
</a>""" for x in staff)
    desc = "라이징힐즈 총괄 이사 신동화와 함께 네이버 플레이스·스마트스토어·병의원·GEO 마케팅을 맡는 팀 구성원과 칼럼을 소개합니다."
    html_ = head("라이징힐즈 팀 | 분야별 담당자와 칼럼", desc, path, ld) + header("/team/")
    html_ += f"""    <main class="list-wrap">
      {crumbs_html(items)}
      {sub_tabs("/about/", "/team/")}
      <section class="list-hero"><p class="kicker">RISING HILLS TEAM</p><h1>라이징힐즈 팀</h1><p>{e(desc)}</p></section>
      <div class="card-grid">{rows}</div>
      {team_section(team_posts, title="팀 칼럼 최신 글")}
      {cta_box()}
    </main>
"""
    out.append((path, html_ + FOOTER, max([t["date"] for t in team_posts if t.get("date")] or ["2026-12-08"])))
    return out


def list_page(posts, cat_key=None, tposts=(), team_posts=(), naver=((), ()), staff=()):
    if cat_key:
        cat = CATS[cat_key]
        path = f"/insights/topic/{cat_key}/"
        title = f"{cat['name']} 칼럼 | 라이징힐즈"
        h1 = f"{cat['name']} 칼럼"
        desc = f"라이징힐즈 총괄 이사 신동화가 실제 운영 기록과 공식 자료로 정리한 {cat['name']} 칼럼 모음입니다."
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
      {tistory_all_section(tposts, team_posts, staff, cat_key)}
      {naver_section(naver[0], naver[1], cat_key)}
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
      {sub_tabs(pg.get('nav_active') or path, path)}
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


def team_plan(staff):
    """content/team_plan.json(대표가 확정한 직원 주제표) → dist/team-plan.json. 직원 PC가 발행 전에 읽어
    '오늘 주제가 내 담당인지' 확인한다. 같은 사람·같은 날 2개, 같은 제목 2개, 없는 직원·분야는 빌드 실패."""
    src = CONTENT / "team_plan.json"
    if not src.exists():
        return 0
    d = json.loads(src.read_text(encoding="utf-8"))
    slugs = {x["slug"] for x in staff}
    seen, titles = set(), set()
    for t in d["items"]:
        for k in ("date", "slug", "cat", "category", "title", "status"):
            if not t.get(k):
                raise SystemExit(f"team_plan: {k} 없음 → {t}")
        if t["slug"] not in slugs:
            raise SystemExit(f"team_plan: 활성 직원이 아님 → {t['slug']}")
        if t["cat"] not in ("place", "smartstore", "medical", "geo"):
            raise SystemExit(f"team_plan: 분야 키 오류 → {t}")
        key = (t["slug"], t["date"])
        norm = re.sub(r"[\s\[\]·/,.?—-]|교체", "", t["title"])
        if key in seen or norm in titles:
            raise SystemExit(f"team_plan: 중복 → {t['slug']} {t['date']} {t['title']}")
        seen.add(key); titles.add(norm)
    out = {k: v for k, v in d.items() if not k.startswith("_")}
    out["items"] = sorted(d["items"], key=lambda t: (t["date"], t["slug"]))
    (DIST / "team-plan.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return len(out["items"])



# ── 광고주 후기(content/reviews.json → /cases/reviews/ + 메인 화면 흐르는 후기) ──────────────
REVIEW_NOTE = ("라이징힐즈 마케팅 서비스를 이용한 광고주와 담당자의 카카오톡 대화 화면으로, 광고주의 게시 동의를 받아 소개합니다(후기 작성 대가 없음). "
               "매장명 등 일부 정보는 광고주 요청에 따라 가렸고, 카드 문구는 대화에서 발췌했습니다(생략한 부분은 … 로 표시). "
               "날짜는 대화 화면에 표시된 날짜이며, 날짜 표시가 없는 화면은 순위표 날짜로 연·월만 적었습니다. 최신순으로 정렬했습니다. "
               "개별 광고주의 당시 경험이며, 일반적인 성과나 앞으로의 순위·문의·매출을 보장하지 않습니다.")
HOME_REVIEW_NOTE = ("광고주의 게시 동의를 받은 실제 카카오톡 대화입니다(후기 대가 없음, 최신순, 생략은 … 로 표시). "
                    "개별 광고주의 당시 경험으로 같은 결과를 보장하지 않습니다.")


def load_reviews():
    f = CONTENT / "reviews.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    if d.get("publish") is not True:   # 게시 스위치: 광고주 동의·대가 확인 전에는 false
        return None
    ids = set()
    for r in d["items"]:
        for k in ("id", "img", "quote", "w", "h"):
            if not r.get(k):
                raise SystemExit(f"reviews: {k} 없음 → {r.get('id')}")
        if r["id"] in ids or not (DIST / r["img"].lstrip("/")).exists():
            raise SystemExit(f"reviews: 중복 id 또는 이미지 없음 → {r['id']}")
        ids.add(r["id"])
    return d


def review_meta(r):
    return " · ".join(x for x in (r.get("kind") or "", r.get("industry") or "", "플레이스 마케팅" if r.get("service") == "place" else "", r.get("period") or "날짜 미표기") if x)


def review_label(r):
    return r.get("industry") or "플레이스 관리"


def review_q(r):
    q = r["quote"]
    return q if q.startswith("(") else f"“{q}”"


LIGHTBOX = """<dialog class="lightbox" id="lightbox" aria-label="후기 크게 보기"><form method="dialog"><button class="lightbox-close" aria-label="닫기">닫기 ✕</button></form><img alt="" /></dialog>
<script>(()=>{const d=document.getElementById('lightbox');if(!d)return;const im=d.querySelector('img');
document.querySelectorAll('[data-full]').forEach(b=>b.addEventListener('click',()=>{im.src=b.dataset.full;im.alt=b.dataset.alt||'';d.showModal();}));
d.addEventListener('click',ev=>{if(ev.target===d)d.close();});})();</script>"""


def reviews_page(d):
    path = "/cases/reviews/"
    items = [("홈", "/"), ("관리 사례", "/cases/"), ("광고주 후기", path)]
    title = "광고주 후기 | 카카오톡 실제 대화 | 라이징힐즈 플레이스 마케팅"
    desc = f"라이징힐즈 광고주와 나눈 카카오톡 대화 {len(d['items'])}개 화면. 맛집·카페·병의원·학원 등 플레이스 상위노출 관리 광고주와의 실제 대화 화면을 게시 동의를 받아 최신순으로 소개합니다."
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "라이징힐즈 광고주 후기", "url": SITE + path,
           "description": desc, "publisher": {"@id": ORG_ID}, "inLanguage": "ko-KR"}, breadcrumb_ld(items)]
    cards = "".join(f"""<figure class="review-card" id="{e(r['id'])}">
  <button type="button" class="review-open" data-full="{e(r['img'])}" data-alt="{e(review_label(r))} 광고주 카카오톡 후기 원문" aria-label="{e(review_label(r))} 광고주 후기 크게 보기">
    <img src="{e(r['img'])}" width="{r['w']}" height="{r['h']}" loading="lazy" alt="{e(review_label(r))} 광고주 카카오톡 대화 화면: {e(r['quote'][:60])}" />
  </button>
  <figcaption><p class="review-quote">{e(review_q(r))}</p><p class="review-meta">{e(review_meta(r))}</p></figcaption>
</figure>""" for r in d["items"])
    out = head(title, desc, path, ld) + header("/cases/reviews/")
    out += f"""    <main class="article-wrap page-reviews">
      {crumbs_html(items)}
      {sub_tabs("/cases/", path)}
      <article class="article">
        <p class="kicker">CASES · CLIENT REVIEWS</p>
        <h1>광고주 후기</h1>
        <p class="lead">광고주와 나눈 카카오톡 대화 {len(d['items'])}개 화면(상담·진행·성과 보고)을 최신순으로 모았습니다. 화면을 누르면 크게 볼 수 있습니다.</p>
        <p class="review-notice">{e(REVIEW_NOTE)}</p>
        <div class="review-grid">{cards}</div>
        <p class="review-notice">일자별 순위 기록은 <a href="/cases/">관리 사례</a>에서 볼 수 있습니다.</p>
      </article>
      {cta_box("place")}
    </main>
{LIGHTBOX}
"""
    return out + FOOTER


def home_reviews(d):
    """메인 화면 '광고주 후기' 흐르는 두 줄 — 받은 후기 전부, 최신순(윗줄이 최신). 카톡 화면 썸네일 + 글자(검색·AI가 읽을 수 있게)."""
    pick = d["items"]
    half = (len(pick) + 1) // 2
    def row(rs, cls):
        one = "".join(f'<a class="voice-card" href="/cases/reviews/#{e(r["id"])}">'
                      + (f'<img class="voice-shot" src="{e(r["thumb"])}" width="{r["tw"]}" height="{r["th"]}" loading="lazy" decoding="async" alt="" />' if r.get("thumb") else "")
                      + f'<span class="voice-tag">{e(review_label(r))}</span>'
                      f'<p>{e(review_q(r))}</p><span class="voice-src">{e(r.get("period") or "날짜 미표기")} · 카카오톡 화면 보기 →</span></a>' for r in rs)
        dup = one.replace('<a class="voice-card"', '<a class="voice-card" tabindex="-1"').replace('loading="lazy"', 'loading="lazy" data-dup="1"')
        sec = max(70, round(len(rs) * 5.5))
        return f'<div class="voice-row {cls}"><div class="voice-track" style="animation-duration:{sec}s">{one}<div class="voice-dup" aria-hidden="true">{dup}</div></div></div>'
    return f"""<section class="voices" id="reviews" aria-labelledby="voices-title">
        <div class="voices-head">
          <div class="section-label">Client voices</div>
          <h2 id="voices-title">광고주가 직접 보낸 말</h2>
          <p>{e(HOME_REVIEW_NOTE)}</p>
        </div>
        {row(pick[:half], "to-left")}
        {row(pick[half:], "to-right")}
        <div class="voices-foot"><button type="button" class="voices-pause" aria-pressed="false">흐름 멈춤</button><a href="/cases/reviews/">광고주 카카오톡 {len(pick)}개 화면 전체 보기 →</a></div>
        <script>(()=>{{const s=document.querySelector('.voices');const b=s&&s.querySelector('.voices-pause');b&&b.addEventListener('click',()=>{{const p=s.classList.toggle('paused');b.setAttribute('aria-pressed',p);b.textContent=p?'다시 흐르게':'흐름 멈춤';}});}})();</script>
      </section>"""


def write_rss(posts):
    """홈페이지 자체 칼럼 RSS(dist/insights/rss.xml, 2026-12-10 네이버 서치어드바이저 RSS 제출용).
    13:00 칼럼 발행의 허용 폴더(dist/insights/) 안에 둔다. 빌드 시각(lastBuildDate)은 넣지 않아 내용이 같으면 파일도 같다."""
    import email.utils

    def rfc(p):
        t = dt.datetime.fromisoformat(pub_ts(p))
        if t.tzinfo is None:   # 날짜만 있는 글은 그날 0시(한국 시각)
            t = t.replace(tzinfo=dt.timezone(dt.timedelta(hours=9)))
        return email.utils.format_datetime(t)

    def full(p):   # 네이버 RSS 제출 요건: 본문 전체 공개(요약 + 본문 HTML, 사이트 안 주소는 절대 주소로)
        body = md(p["_body"])
        body = re.sub(r'(\s(?:href|src))="/(?!/)', lambda m: f'{m.group(1)}="{SITE}/', body)
        lead = "".join(f"<li>{e(x)}</li>" for x in (p.get("summary") or []))
        return (f"<p>{e(p.get('description') or '')}</p>" + (f"<ul>{lead}</ul>" if lead else "") + body)

    items = []
    for p in posts[:50]:   # posts 는 공개 시각 최신순
        link = f"{SITE}/insights/{p['slug']}/"
        items.append(
            "    <item>\n"
            f"      <title>{e(p['title'])}</title>\n"
            f"      <link>{link}</link>\n"
            f'      <guid isPermaLink="true">{link}</guid>\n'
            f"      <pubDate>{rfc(p)}</pubDate>\n"
            f"      <category>{e(CATS[p['category']]['name'])}</category>\n"
            f"      <description>{e(full(p))}</description>\n"
            "    </item>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
           "  <channel>\n"
           "    <title>라이징힐즈 RISING HILLS 인사이트</title>\n"
           f"    <link>{SITE}/insights/</link>\n"
           f'    <atom:link href="{SITE}/insights/rss.xml" rel="self" type="application/rss+xml" />\n'
           "    <description>플레이스·스마트스토어·병의원·GEO 마케팅 실무 칼럼</description>\n"
           "    <language>ko</language>\n"
           + "\n".join(items) + ("\n" if items else "") +
           "  </channel>\n</rss>\n")
    (DIST / "insights").mkdir(parents=True, exist_ok=True)
    (DIST / "insights" / "rss.xml").write_text(xml, encoding="utf-8", newline="\n")


def main():
    posts = load_posts()
    tposts = load_tistory()
    staff, team_posts = load_team()
    naver = load_naver()
    for p in posts:
        assert p["category"] in CATS, p["_src"]
    posts.sort(key=lambda p: (pub_ts(p), p["slug"]), reverse=True)
    pages = [load(p) for p in sorted((CONTENT / "pages").glob("*.md"))]
    rv = load_reviews()
    if not rv:   # 후기 비공개: 메뉴·탭·연결 문장 모두 뺌
        SUBNAV.pop("/cases/", None)
        for pg in pages:
            pg["_body"] = re.sub(r"<!--REVIEWS_LINK-->.*?<!--/REVIEWS_LINK-->", "", pg["_body"], flags=re.S)

    # 사이트맵 날짜는 '내용이 실제로 바뀐 날'(가장 최근 글 날짜)로 고정 — 날마다 빌드해도 내용이 같으면 파일이 바뀌지 않음
    latest = max([iso(p.get("updated", p["date"])) for p in posts] + [t["date"] for t in list(tposts) + list(team_posts) + list(naver[1]) if t.get("date")])
    urls = [("/", latest)]
    for p in posts:
        write(f"/insights/{p['slug']}/", article_page(p, posts, tposts, team_posts))
        urls.append((f"/insights/{p['slug']}/", iso(p.get("updated", p["date"]))))
    # 공개 대상이 아닌 칼럼(초안·공개 시각 전·삭제)의 예전 글 페이지가 남지 않게 지운다(칼럼 원고가 있는 slug 폴더만 대상)
    live = {p["slug"] for p in posts}
    known = {load(f).get("slug") for f in (CONTENT / "insights").glob("*.md")}
    for d in (DIST / "insights").iterdir():
        if d.is_dir() and d.name not in live and d.name in known:
            shutil.rmtree(d)
    write("/insights/", list_page(posts, tposts=tposts, team_posts=team_posts, naver=naver, staff=staff))
    urls.append(("/insights/", latest))
    for path, page_html, d in team_pages(staff, team_posts):
        write(path, page_html)
        urls.append((path, d))
    for pg in pages:
        write(pg["path"], plain_page(pg, posts))
        urls.append((pg["path"], iso(pg.get("updated") or pg.get("date") or dt.date.today())))
    if rv:
        write("/cases/reviews/", reviews_page(rv))
        urls.append(("/cases/reviews/", rv.get("updated", "2026-12-09")))
    elif (DIST / "cases" / "reviews").exists():
        shutil.rmtree(DIST / "cases" / "reviews")

    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u, d in urls:
        sm.append(f"  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>")
    sm.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(sm) + "\n", encoding="utf-8", newline="\n")
    write_rss(posts)

    # 홈 화면 '최신 칼럼' 섹션 갱신 (표시용 주석 사이를 교체)
    idx = DIST / "index.html"
    s = idx.read_text(encoding="utf-8")
    latest = home_latest(posts, tposts, team_posts, naver[1]) or '<p class="empty">곧 첫 칼럼이 올라옵니다.</p>'
    s2 = re.sub(r"(<!-- LATEST_INSIGHTS_START -->).*?(<!-- LATEST_INSIGHTS_END -->)",
                lambda m: m.group(1) + latest + m.group(2), s, flags=re.S)
    if s2 != s:
        idx.write_text(s2, encoding="utf-8", newline="\n")
    s = idx.read_text(encoding="utf-8")
    s2 = re.sub(r"(<!-- REVIEWS_START -->).*?(<!-- REVIEWS_END -->)", lambda m: m.group(1) + (home_reviews(rv) if rv else "") + m.group(2), s, flags=re.S)
    cases_plain = '<a href="/cases/">CASES</a>'
    cases_sub = ('<div class="nav-item"><a href="/cases/">CASES</a><button type="button" class="nav-toggle" aria-expanded="false" aria-controls="sub-cases" aria-label="CASES 하위 메뉴"><span aria-hidden="true">▾</span></button>'
                 '<div class="nav-sub" id="sub-cases"><a href="/cases/">관리 사례</a><a href="/cases/reviews/">광고주 후기</a></div></div>')
    s2 = s2.replace(cases_sub, cases_plain) if not rv else (s2 if cases_sub in s2 else s2.replace(cases_plain, cases_sub, 1))
    if s2 != s:
        idx.write_text(s2, encoding="utf-8", newline="\n")
    n_plan = team_plan(staff)
    print(f"칼럼 {len(posts)}편, 일반 페이지 {len(pages)}개, 사이트맵 {len(urls)}개 주소, 팀 주제표 {n_plan}개")


if __name__ == "__main__":
    main()
