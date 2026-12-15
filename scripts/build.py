"""
data/*.yml + data/publications.json  →  _site/ (정적 HTML)

실행:  python scripts/build.py
미리보기:  python -m http.server 8000 -d _site   →  http://localhost:8000
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

import yaml

from icons import icon_svg

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "_site"

e = lambda s: html.escape(str(s or ""), quote=True)  # noqa: E731


def load(name):
    with open(DATA / name, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


SITE = load("site.yml")
PROF = load("professor.yml")
MEMBERS = load("members.yml")
TOPICS = load("research.yml")["topics"]
NEWS = load("news.yml")
PUBS = json.loads((DATA / "publications.json").read_text(encoding="utf-8")) if (DATA / "publications.json").exists() else []
TOPIC_BY_SLUG = {t["slug"]: t for t in TOPICS}
ASSET_V = hashlib.md5(((ROOT / "assets/style.css").read_bytes() + (ROOT / "assets/main.js").read_bytes())).hexdigest()[:8]
UPDATED = dt.datetime.fromtimestamp((DATA / "publications.json").stat().st_mtime).strftime("%Y.%m.%d") if PUBS else "-"


# ───────── 이름 매칭 (논문 저자 중 연구실 구성원 굵게) ─────────
def name_key(n: str) -> str:
    toks = re.sub(r"[‐‑–—\-.]", "", n.lower()).split()
    return " ".join(sorted(toks))


LAB_NAMES: set[str] = set()


def _collect(p):
    for n in [p.get("name_en"), p.get("name_ko"), *(p.get("aliases") or [])]:
        if n:
            LAB_NAMES.add(name_key(n))


_collect(PROF)
for g in MEMBERS.get("current", []) + MEMBERS.get("alumni", []):
    for p in g["people"]:
        _collect(p)


def authors_html(authors):
    out = []
    for a in authors:
        out.append(f"<b>{e(a)}</b>" if name_key(a) in LAB_NAMES else e(a))
    if len(out) > 12:
        out = out[:10] + ["…"] + out[-1:]
    return ", ".join(out)


# ───────── 공통 레이아웃 ─────────
NAV = [
    ("index.html", "Home"),
    ("members.html", "Members", [("professor.html", "Professor", "교수"), ("members.html", "Members", "구성원"), ("alumni.html", "Alumni", "졸업생")]),
    # Research 는 눌러서 카드 목록 페이지로 가고, ▾ 하위 메뉴에서 각 분야 상세 페이지로 바로 이동한다
    ("research.html", "Research", [(f"research/{t['slug']}.html", t["title"], "") for t in TOPICS], "link"),
    ("publications.html", "Publications"),
    ("awards.html", "News", [("awards.html", "Awards", "수상"), ("conferences.html", "Conferences", "학회 참석"), ("events.html", "Events", "연구실 행사")]),
]


# ───────── 첫 화면 인트로 (메인 페이지, 브라우저 탭마다 처음 한 번) ─────────
# 시간 흐름은 전부 CSS(style.css 'v11 인트로')에 있어서 JS 가 실패해도 저절로 사라진다.
# main.js 는 클릭/키로 건너뛰기와 정리만 한다. '움직임 줄이기' 설정 사용자에게는 나오지 않는다.
INTRO_HEAD = """<script>try{if(!sessionStorage.getItem('amhl-intro')&&!matchMedia('(prefers-reduced-motion: reduce)').matches){document.documentElement.classList.add('intro');sessionStorage.setItem('amhl-intro','1')}}catch(e){}</script>
"""


def intro_html(rel: str = "") -> str:
    return f"""<div class="intro-overlay" aria-hidden="true">
  <div class="intro-inner">
    <div class="intro-logo"><img src="{rel}assets/logo-mark.svg" alt=""><span class="intro-shine"></span></div>
    <div class="intro-name">{e(SITE['name_en'])}</div>
    <div class="intro-ko">{e(SITE['name_ko'])}</div>
  </div>
  <svg class="intro-waves" viewBox="0 0 1440 220" preserveAspectRatio="none">
    <path class="iw iw1" d="M0 120 C 180 60 360 180 540 120 S 900 60 1080 120 S 1350 170 1440 110"/>
    <path class="iw iw2" d="M0 150 C 200 100 380 200 600 150 S 960 100 1160 150 S 1380 190 1440 150"/>
    <path class="iw-fill" d="M0 170 C 220 130 420 215 660 170 S 1020 130 1240 170 S 1400 200 1440 180 V220 H0 Z"/>
  </svg>
  <span class="intro-skip">클릭하면 건너뜁니다</span>
</div>
"""


def og_tags(title: str, desc: str, path: str) -> str:
    """링크를 보낼 때 보이는 미리보기 (카카오톡·슬랙 등). 대표 이미지는 assets/og-image.jpg (메인 상단과 같은 그림)."""
    base = str(SITE.get("share_url") or SITE["url"]).rstrip("/")
    url = f"{base}/" + ("" if path == "index.html" else path)
    img = f"{base}/assets/og-image.jpg?v={hashlib.md5((ROOT / 'assets/og-image.jpg').read_bytes()).hexdigest()[:8]}"
    return "\n".join([
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{e(SITE["name_en"])}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:url" content="{e(url)}">',
        f'<meta property="og:image" content="{e(img)}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:image" content="{e(img)}">',
    ])


def page(title: str, body: str, active: str, rel: str = "", desc: str = "") -> str:
    def nav_item(item):
        href, label, *rest = item
        sub = rest[0] if rest else []
        as_link = len(rest) > 1 and rest[1] == "link"
        on = href == active or any(h == active for h, *_ in sub)
        if not sub:
            return f'<a href="{rel}{href}"{" class=active aria-current=page" if on else ""}>{label}</a>'
        caret = '<svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M2 3.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>'
        if as_link:
            # 이름은 페이지 링크, 옆 ▾ 버튼(또는 마우스 올리기)으로 하위 메뉴
            a = (f'<span class="nav-parent nav-split{" active" if on else ""}"><a href="{rel}{href}"{" aria-current=page" if href == active else ""}>{label}</a>'
                 f'<button type="button" class="nav-drop" aria-expanded="false" aria-haspopup="true" aria-label="{label} 하위 메뉴">{caret}</button></span>')
        else:
            a = f'<button type="button" class="nav-parent nav-drop{" active" if on else ""}" aria-expanded="false" aria-haspopup="true">{label}{caret}</button>'
        items = "".join(f'<a href="{rel}{h}"{" class=on aria-current=page" if h == active else ""}>{l}</a>' for h, l, k in sub)
        return f'<div class="nav-group">{a}<div class="nav-sub">{items}</div></div>'
    nav = "".join(nav_item(i) for i in NAV)
    c = SITE["contact"]
    full_title = f"{title} | {SITE['name_en']}" if title else f"{SITE['name_en']} | {SITE['name_ko']}"
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(desc or SITE['tagline'])}">
{og_tags(full_title, desc or SITE['name_ko'] + ' · ' + SITE['university'], active)}
<link rel="preconnect" href="https://cdn.jsdelivr.net">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="{rel}assets/style.css?v={ASSET_V}">
<link rel="icon" href="{rel}assets/favicon.svg" type="image/svg+xml">
{INTRO_HEAD if active == "index.html" else ""}</head>
<body>
{intro_html(rel) if active == "index.html" else ""}<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{rel}index.html">
      <img class="brand-logo" src="{rel}assets/logo-mark.svg" alt="{e(SITE['short'])}" width="96" height="20">
      <span class="brand-text"><strong>{e(SITE['name_en'])}</strong><small>{e(SITE['name_ko'])}</small></span>
    </a>
    <button class="nav-toggle" aria-label="메뉴 열기" aria-expanded="false"><span></span><span></span><span></span></button>
    <nav class="site-nav">{nav}</nav>
  </div>
</header>
<main>
{body}
</main>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div class="footer-id">
      <a class="footer-univ" href="https://www.inha.ac.kr/" target="_blank" rel="noopener"><img src="{rel}assets/img/inha-logo-white.png" alt="인하대학교 INHA UNIVERSITY" width="886" height="251"></a>
      <div class="footer-lab"><div class="footer-brand">{e(SITE['name_en'])}</div>
      <div class="muted">{e(SITE['university'])}</div></div>
    </div>
    <div class="footer-contact">
      <div>{e(c['address'])}</div>
      <div>Tel. {e(c['phone'])} · <a href="mailto:{e(c['email'])}">{e(c['email'])}</a></div>
    </div>
  </div>
  <div class="wrap footer-bottom muted">© {dt.date.today().year} {e(SITE['name_en'])} · Publications auto-synced from OpenAlex · Last update {UPDATED}</div>
</footer>
<script src="{rel}assets/main.js?v={ASSET_V}" defer></script>
</body>
</html>"""


def page_head(eyebrow: str, title: str, lead: str = "") -> str:
    return f"""<section class="page-head"><div class="wrap">
  <div class="eyebrow">{e(eyebrow)}</div>
  <h1>{e(title)}</h1>
  {f'<p class="lead">{e(lead)}</p>' if lead else ''}
</div></section>"""


# ───────── 논문 항목 ─────────
def pub_item(p, rel=""):
    bits = [f"<i>{e(p.get('venue'))}</i>"] if p.get("venue") else []
    if p.get("volume"):
        bits.append(f"Vol. {e(p['volume'])}" + (f"({e(p['issue'])})" if p.get("issue") else ""))
    if p.get("pages"):
        bits.append(e(p["pages"]))
    badges = []
    if p.get("index"):
        badges.append(f'<span class="badge badge-{e(p["index"].lower())}">{e(p["index"])}</span>')
    if p.get("kind") == "conference":
        badges.append('<span class="badge badge-conf">Conference</span>')
    topics = "".join(
        f'<a class="chip" href="{rel}research/{t}.html">{e(TOPIC_BY_SLUG[t]["title"])}</a>'
        for t in p.get("topics", []) if t in TOPIC_BY_SLUG
    )
    link = f' <a class="doi" href="https://doi.org/{e(p["doi"])}" target="_blank" rel="noopener">DOI ↗</a>' if p.get("doi") else ""
    search = f"{p.get('title','')} {' '.join(p.get('authors', []))} {p.get('venue','')}".lower()
    return f"""<li class="pub" data-year="{e(p.get('year'))}" data-kind="{e(p.get('kind'))}" data-index="{e(p.get('index'))}" data-topics="{e(' '.join(p.get('topics', [])))}" data-search="{e(search)}">
  <div class="pub-title">{e(p['title'])}</div>
  <div class="pub-authors">{authors_html(p.get('authors', []))}</div>
  <div class="pub-meta">{''.join(badges)}{', '.join(bits)} ({e(p.get('year'))}){link}</div>
  {f'<div class="pub-topics">{topics}</div>' if topics else ''}
</li>"""


def initials(p):
    n = p.get("name_ko") or p.get("name_en") or "?"
    return n[1:] if len(n) == 3 and re.match(r"[가-힣]", n) else n[:2]


def avatar(p, rel=""):
    if p.get("photo"):
        return f'<img class="avatar" src="{rel}{e(p["photo"])}" alt="{e(p.get("name_ko"))}" loading="lazy">'
    return f'<div class="avatar avatar-ph" aria-hidden="true">{e(initials(p))}</div>'


def wave_svg():
    return """<svg class="hero-waves" viewBox="0 0 1440 320" preserveAspectRatio="none" aria-hidden="true">
<path class="w1" d="M0,192 C180,140 360,240 540,208 C720,176 900,96 1080,128 C1260,160 1350,224 1440,208 L1440,320 L0,320Z"/>
<path class="w2" d="M0,240 C200,200 400,280 640,250 C880,220 1040,170 1240,200 C1340,215 1400,240 1440,236 L1440,320 L0,320Z"/>
<path class="w3" d="M0,280 C240,260 480,300 720,284 C960,268 1200,250 1440,272 L1440,320 L0,320Z"/>
</svg>"""


# ───────── 페이지들 ─────────
def build_index():
    recent = PUBS[:2]  # 옆 '소식'(5개) 칸과 세로 길이가 비슷하도록
    feed = sorted(
        [{"date": str(a["date"]), "tag": "Award", "title": a["title"], "sub": a.get("who", ""), "href": f"awards.html#{news_anchor('award', a)}"} for a in NEWS.get("awards", [])]
        + [{"date": str(v["date"]), "tag": "Event", "title": v["title"], "sub": v.get("text", ""), "href": f"events.html#{news_anchor('event', v)}"} for v in NEWS.get("events", [])],
        key=lambda x: x["date"], reverse=True)[:5]

    topics = "".join(f"""<a class="topic-card" href="research/{t['slug']}.html">
  <div class="topic-icon">{icon_svg(t.get('icon', ''))}</div>
  <h3>{e(t['title'])}</h3><div class="topic-en">{e(t['title_en'])}</div>
  <span class="topic-count">{sum(1 for p in PUBS if t['slug'] in p['topics'])} papers →</span>
</a>""" for t in TOPICS if t.get("home", True))
    latest = PUBS[0] if PUBS else None
    hero_card = f"""<a class="hero-card" href="publications.html">
      <div class="hero-card-tag"><span class="pulse"></span>Latest publication · 자동 업데이트</div>
      <div class="hero-card-title">{e(latest['title'])}</div>
      <div class="hero-card-meta">{e(latest.get('venue'))} · {e(latest.get('date') or latest.get('year'))}</div>
    </a>""" if latest else ""

    body = f"""
<section class="hero">
  <div class="wrap hero-inner">
    <div class="hero-text">
    <div class="eyebrow light">{e(SITE['university_en'])}</div>
    <h1>{e(SITE['name_en'])}</h1>
    <p class="hero-ko">{e(SITE['name_ko'])}</p>
    </div>
    {hero_card}
  </div>
  {wave_svg()}
</section>


<section class="section wrap">
  <div class="section-head"><div><div class="eyebrow">Research</div><h2>연구 분야</h2></div><a class="more" href="research.html">전체 보기 →</a></div>
  <div class="topic-grid">{topics}</div>
</section>

<section class="section wrap lab-band">
  <div class="lab-photo"><img src="assets/img/lab/lab-group.jpg" alt="응용해양유체역학 연구실 구성원" loading="lazy"></div>
  <div>
    <div class="eyebrow">Our Lab</div>
    <h2>함께 연구하는 사람들</h2>
    <p class="muted">박사 연구원과 석사과정·학부 연구생이 수치해석 코드 개발부터 조파수조 실험까지 함께 수행합니다. 연구실을 거쳐 간 졸업생들은 조선·해양 산업과 연구기관에서 활약하고 있습니다.</p>
    <a class="btn btn-dark" href="members.html">구성원 보기</a>
  </div>
</section>

<section class="section section-alt"><div class="wrap two-col">
  <div>
    <div class="section-head"><div><div class="eyebrow">Recent Publications</div><h2>최근 논문</h2></div><a class="more" href="publications.html">전체 →</a></div>
    <ul class="pub-list compact">{''.join(pub_item(p) for p in recent)}</ul>
  </div>
  <div>
    <div class="section-head"><div><div class="eyebrow">News</div><h2>소식</h2></div><a class="more" href="awards.html">전체 →</a></div>
    <ul class="feed">{''.join(f'<li><a class="feed-link" href="{f["href"]}"><time>{e(f["date"].replace("-", "."))}</time><span class="tag tag-{f["tag"].lower()}">{f["tag"]}</span><div><div class="feed-title">{e(f["title"])}</div>{f"<div class=muted>{e(f['sub'])}</div>" if f["sub"] else ""}</div><span class="feed-go" aria-hidden="true">→</span></a></li>' for f in feed)}</ul>
  </div>
</div></section>

<section class="section wrap contact-band">
  <div>
    <div class="eyebrow">Contact</div>
    <h2>연구실에 관심이 있으신가요?</h2>
    <p class="muted">대학원 진학·학부 연구생·공동연구 문의를 환영합니다.</p>
  </div>
  <div class="contact-box">
    <div><span class="muted">Address</span>{e(SITE['contact']['address'])}</div>
    <div><span class="muted">Phone</span>{e(SITE['contact']['phone'])}</div>
    <div><span class="muted">Email</span><a href="mailto:{e(SITE['contact']['email'])}">{e(SITE['contact']['email'])}</a></div>
  </div>
</section>"""
    (OUT / "index.html").write_text(page("", body, "index.html"), encoding="utf-8")


def build_members():
    P = PROF
    links = "".join(f'<a class="chip" href="{e(u)}" target="_blank" rel="noopener">{e(k)} ↗</a>' for k, u in (P.get("links") or {}).items() if u)
    tl = lambda items: "".join(f'<li><span class="tl-period">{e(i["period"])}</span><span>{e(i["text"])}</span></li>' for i in items)  # noqa: E731
    prof = f"""<section class="section wrap">
  <div class="prof">
    <div class="prof-side">
      {avatar(P).replace('class="avatar', 'class="avatar avatar-lg')}
      <h2>{e(P['name_ko'])} <span class="muted">{e(P['name_en'])}</span></h2>
      <div class="muted">{e(P['title'])}</div>
      <ul class="kv">
        <li><span>Office</span>{e(P.get('office'))}</li>
        <li><span>Phone</span>{e(P.get('phone'))}</li>
        <li><span>Email</span><a href="mailto:{e(P.get('email'))}">{e(P.get('email'))}</a></li>
      </ul>
      <div class="chips">{links}</div>
    </div>
    <div class="prof-main">
      <h3>연구 분야</h3><div class="chips">{''.join(f'<span class="chip plain">{e(i)}</span>' for i in P.get('interests', []))}</div>
      <h3>학력</h3><ul class="timeline">{tl(P.get('education', []))}</ul>
      <h3>경력</h3><ul class="timeline">{tl(P.get('career', []))}</ul>
    </div>
  </div>
</section>"""

    cur = ""
    for g in MEMBERS.get("current", []):
        cards = "".join(f"""<article class="member">
  {avatar(p)}
  <div>
    <h4>{e(p['name_ko'])} <span class="muted">{e(p.get('name_en'))}</span></h4>
    <div class="member-degree">{e(p.get('degree'))}</div>
    {f'<div class="member-thesis">“{e(p["thesis"])}”</div>' if p.get('thesis') else ''}
    <div class="chips">{''.join(f'<span class="chip plain sm">{e(i)}</span>' for i in p.get('interests', []))}</div>
    {f'<a class="member-email" href="mailto:{e(p["email"])}">{e(p["email"])}</a>' if p.get('email') else ''}
  </div>
</article>""" for p in g["people"])
        cur += f'<h3 class="group-title">{e(g["group"])}<span class="count">{len(g["people"])}</span></h3><div class="member-grid">{cards}</div>'

    alum = ""
    for g in MEMBERS.get("alumni", []):
        rows = "".join(
            f'<tr><td class="nowrap"><div class="alum-name">{avatar(p).replace('class="avatar', 'class="avatar avatar-sm')}<b>{e(p["name_ko"])}</b></div></td><td class="nowrap muted">{e(p.get("graduated")) or "—"}</td><td>{e(p.get("thesis")) or "<span class=muted>—</span>"}</td></tr>'
            for p in sorted(g["people"], key=lambda x: str(x.get("graduated") or "9999"), reverse=True))
        alum += f'<h3 class="group-title">{e(g["group"])}<span class="count">{len(g["people"])}</span></h3><div class="table-wrap"><table class="alumni"><thead><tr><th>이름</th><th>졸업</th><th>학위논문</th></tr></thead><tbody>{rows}</tbody></table></div>'

    n_cur = sum(len(g["people"]) for g in MEMBERS.get("current", []))
    n_alum = sum(len(g["people"]) for g in MEMBERS.get("alumni", []))
    pages = [
        ("professor.html", "Professor", "Professor", "지도교수", f"{P['name_ko']} 교수 · {P['title']}", prof),
        ("members.html", "Members", "Members", "구성원", f"박사 연구원과 석사과정·학부 연구생 {n_cur}명이 함께 연구하고 있습니다.",
         f'<section class="section"><div class="wrap">{cur}</div></section>'),
        ("alumni.html", "Alumni", "Alumni", "졸업생", f"연구실을 거쳐 간 졸업생 {n_alum}명과 학위논문입니다.",
         f'<section class="section wrap">{alum}</section>'),
    ]
    redirect = """<script>(function(){var h=location.hash;if(h==='#professor')location.replace('professor.html');else if(h==='#alumni')location.replace('alumni.html');})();</script>"""
    for href, title, eyebrow, h1, lead, content in pages:
        body = page_head(eyebrow, h1, lead) + content + (redirect if href == "members.html" else "")
        (OUT / href).write_text(page(title, body, href), encoding="utf-8")


def media(src, rel="", alt="", cls=""):
    """이미지 / GIF / mp4 공통 출력. mp4 는 같은 이름의 .jpg 를 포스터로 사용."""
    c = f' class="{cls}"' if cls else ""
    if src.endswith(".mp4"):
        poster = src[:-4] + ".jpg"
        return f'<video{c} src="{rel}{e(src)}" poster="{rel}{e(poster)}" autoplay muted loop playsinline aria-label="{e(alt)}"></video>'
    return f'<img{c} src="{rel}{e(src)}" alt="{e(alt)}" loading="lazy" data-zoom>'


def topic_image(t, rel=""):
    if t.get("image"):
        return f'<div class="fig-frame">{media(t["image"], rel, t["title"])}</div>'
    return f'<div class="img-ph">{icon_svg(t.get("icon", ""))}</div>'


def build_research():
    cards = "".join(f"""<a class="research-card" id="{t['slug']}" href="research/{t['slug']}.html">
  <div class="research-img">{topic_image(t)}</div>
  <div class="research-body">
    <div class="topic-en">{e(t['title_en'])}</div>
    <h3>{e(t['title'])}</h3>
    <p>{e(t['summary'])}</p>
    <span class="topic-count">관련 논문 {sum(1 for p in PUBS if t['slug'] in p['topics'])}편 →</span>
  </div>
</a>""" for t in TOPICS)
    body = page_head("Research", "연구 분야", "각 분야 페이지의 논문 목록은 교수님 논문이 학술 데이터베이스에 등록되면 자동으로 추가됩니다.") + f'<section class="section wrap"><div class="research-grid">{cards}</div></section>'
    (OUT / "research.html").write_text(page("Research", body, "research.html"), encoding="utf-8")

    (OUT / "research").mkdir(exist_ok=True)
    for i, t in enumerate(TOPICS):
        pubs = [p for p in PUBS if t["slug"] in p["topics"]]
        others = "".join(f'<a class="chip" href="{o["slug"]}.html">{e(o["title"])}</a>' for o in TOPICS if o is not t)
        keys = [p for p in pubs if p["kind"] == "journal"][:3]
        key_pubs = (f'<section class="section wrap key-sec"><h3>대표 논문 <span class="muted small">최근 학술지 논문</span></h3><div class="key-pubs">'
                    + "".join(f'<a class="key-pub" href="https://doi.org/{e(p["doi"])}" target="_blank" rel="noopener"><span class="key-year">{e(p.get("year"))}</span><span class="key-title">{e(p["title"])}</span><span class="key-venue">{e(p.get("venue"))}</span></a>' if p.get("doi") else f'<div class="key-pub"><span class="key-year">{e(p.get("year"))}</span><span class="key-title">{e(p["title"])}</span><span class="key-venue">{e(p.get("venue"))}</span></div>' for p in keys)
                    + '</div></section>') if keys else ""
        gal = t.get("gallery") or []
        gallery = (f'<section class="section wrap gallery-sec"><h3>연구 결과</h3><div class="gallery">'
                   + "".join(f'<figure>{media(g["src"], "../", g.get("caption", ""))}<figcaption>{e(g.get("caption"))}</figcaption></figure>' for g in gal)
                   + '</div></section>') if gal else ""
        body = f"""<section class="page-head"><div class="wrap">
  <a class="back" href="../research.html">← 연구 분야</a>
  <div class="eyebrow">{e(t['title_en'])}</div>
  <h1>{e(t['title'])}</h1>
  <p class="lead">{e(t['summary'])}</p>
</div></section>
<section class="section wrap research-detail">
  <div class="research-img large">{topic_image(t, '../')}</div>
  <div>
    <h3>주요 연구 내용</h3>
    <ul class="checks">{''.join(f'<li>{e(x)}</li>' for x in t.get('points', []))}</ul>
  </div>
</section>
{gallery}
{key_pubs}
<section class="section section-alt"><div class="wrap">
  <div class="section-head"><div><div class="eyebrow">Publications</div><h2>관련 논문 <span class="count">{len(pubs)}</span></h2></div><span class="auto-note">● 자동 업데이트 · {UPDATED}</span></div>
  <ul class="pub-list">{''.join(pub_item(p, '../') for p in pubs) or '<li class="muted">아직 분류된 논문이 없습니다.</li>'}</ul>
</div></section>
<section class="section wrap"><h3>다른 연구 분야</h3><div class="chips">{others}</div></section>"""
        (OUT / "research" / f"{t['slug']}.html").write_text(page(t["title"], body, f"research/{t['slug']}.html", rel="../", desc=t["summary"]), encoding="utf-8")


def build_publications():
    by_year = defaultdict(list)
    for p in PUBS:
        by_year[p.get("year") or 0].append(p)
    years = sorted(by_year, reverse=True)
    groups = "".join(
        f'<div class="year-group" data-year-group="{y}"><h3 class="year">{y}<span class="count">{len(by_year[y])}</span></h3><ul class="pub-list">{"".join(pub_item(p) for p in by_year[y])}</ul></div>'
        for y in years)
    topic_opts = "".join(f'<button class="chip" data-filter-topic="{t["slug"]}">{e(t["title"])}</button>' for t in TOPICS)
    n_j = sum(1 for p in PUBS if p["kind"] == "journal")
    n_c = sum(1 for p in PUBS if p["kind"] == "conference")
    body = page_head("Publications", "논문") + f"""
<section class="section wrap">
  <div class="filters">
    <div class="seg" role="tablist">
      <button class="active" data-filter-kind="">전체 <span>{len(PUBS)}</span></button>
      <button data-filter-kind="journal">Journal <span>{n_j}</span></button>
      <button data-filter-kind="conference">Conference <span>{n_c}</span></button>
    </div>
    <div class="seg">
      <button class="active" data-filter-index="">All</button>
      <button data-filter-index="SCIE">SCI(E)</button>
      <button data-filter-index="KCI">KCI</button>
    </div>
    <input class="search" type="search" placeholder="제목, 저자, 학술지 검색" aria-label="논문 검색">
  </div>
  <div class="chips topic-filter"><button class="chip active" data-filter-topic="">전체 분야</button>{topic_opts}</div>
  <p class="result-count muted"></p>
  <div class="pub-groups">{groups}</div>
</section>"""
    (OUT / "publications.html").write_text(page("Publications", body, "publications.html"), encoding="utf-8")


def news_anchor(kind: str, item: dict) -> str:
    """소식 카드 고유 id (메인 '소식'에서 해당 카드로 바로 이동할 때 사용)"""
    key = f"{item.get('date', item.get('year', ''))}{item.get('title', '')}"
    return f"{kind}-{str(item.get('date', item.get('year', ''))).replace('-', '')}-{hashlib.md5(key.encode('utf-8')).hexdigest()[:5]}"


def build_news():
    aw = sorted(NEWS.get("awards", []), key=lambda a: str(a["date"]), reverse=True)
    ev = sorted(NEWS.get("events", []), key=lambda a: str(a["date"]), reverse=True)
    cf = sorted(NEWS.get("conferences", []), key=lambda c: c["year"], reverse=True)
    d = lambda x: e(str(x).replace("-", "."))  # noqa: E731

    def card(img, when, title, sub="", gallery=None, aid=""):
        if img and gallery:
            # 여러 장: 대표 사진을 누르면 라이트박스에서 gallery 를 넘겨 본다 (main.js)
            srcs = e(json.dumps(list(gallery), ensure_ascii=False))
            pic = (f'<div class="card-img has-gallery"><img src="{e(img)}" alt="{e(title)}" loading="lazy" data-zoom data-gallery="{srcs}">'
                   f'<span class="gal-count">사진 {len(gallery)}장</span></div>')
        elif img:
            pic = f'<div class="card-img">{media(img, alt=title)}</div>'
        else:
            pic = '<div class="card-img card-img-ph"></div>'
        return f'<article class="news-card"{f' id="{aid}"' if aid else ""}>{pic}<div class="news-body"><time>{when}</time><h4>{e(title)}</h4>{f"<p class=muted>{e(sub)}</p>" if sub else ""}</div></article>'

    awards = "".join(card(a.get("image"), d(a["date"]), a["title"], a.get("who", ""), a.get("gallery"), news_anchor("award", a)) for a in aw)
    events = "".join(card(v.get("image"), d(v["date"]), v["title"], v.get("text", ""), v.get("gallery"), news_anchor("event", v)) for v in ev)
    with_img = [c for c in cf if c.get("image")]
    no_img = [c for c in cf if not c.get("image")]
    confs = "".join(card(c["image"], str(c["year"]), c["title"], c.get("text", ""), c.get("gallery"), news_anchor("conf", c)) for c in with_img)
    rest = ""
    if no_img:
        chips = "".join(f'<span class="chip plain">{c["year"]} {e(c["title"])}</span>' for c in no_img)
        rest = f'<div class="conf-rest"><span class="muted">그 밖의 참석 학회</span><div class="chips">{chips}</div></div>'
    # 수상 · 학회 참석 · 연구실 행사는 각각 다른 페이지 (상단 메뉴 News ▾)
    pages = [
        ("awards.html", "Awards", "Awards", "수상", "연구실 구성원의 수상 소식입니다.",
         f'<section class="section wrap"><div class="card-grid">{awards}</div></section>'),
        ("conferences.html", "Conferences", "Conferences", "학회 참석", "국내외 학회 참석과 발표 소식입니다. 사진을 누르면 크게 볼 수 있습니다.",
         f'<section class="section wrap"><div class="card-grid">{confs}</div>{rest}</section>'),
        ("events.html", "Events", "Events", "연구실 행사", "MT, 견학, 등산 등 연구실 행사 소식입니다.",
         f'<section class="section wrap"><div class="card-grid">{events}</div></section>'),
    ]
    for href, title, eyebrow, h1, lead, content in pages:
        (OUT / href).write_text(page(title, page_head(eyebrow, h1, lead) + content, href), encoding="utf-8")
    # 옛 주소 news.html(#awards/#conferences/#events) 는 새 페이지로 넘긴다
    (OUT / "news.html").write_text(
        """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>News</title>
<script>var h=location.hash;location.replace(h==='#conferences'?'conferences.html':h==='#events'?'events.html':'awards.html');</script>
<meta http-equiv="refresh" content="0;url=awards.html"></head><body><a href="awards.html">소식 페이지로 이동</a></body></html>""",
        encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets")
    build_index()
    build_members()
    build_research()
    build_publications()
    build_news()
    (OUT / ".nojekyll").write_text("")
    cname = ROOT / "CNAME"
    if cname.exists():
        shutil.copy(cname, OUT / "CNAME")
    print(f"Built {sum(1 for _ in OUT.rglob('*.html'))} pages -> _site/  ({len(PUBS)} publications)")


if __name__ == "__main__":
    main()
