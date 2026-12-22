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
EN = load("en.yml")

# ───────── 언어 (한국어: 루트, 영어: /en/) ─────────
# L: 현재 만드는 언어, A: 영문 페이지에서 assets 로 가는 추가 경로("../"), OUTL: 출력 폴더
L, A, OUTL = "ko", "", OUT
MISSING: set[str] = set()


def tx(ko: str, en: str) -> str:
    """화면 고정 문구: 한국어/영어"""
    return en if L == "en" else ko


def tr(s):
    """yml 에 적힌 한국어 내용 → 영문 페이지에서는 data/en.yml 번역 (없으면 원문)"""
    if L != "en" or s is None or s == "":
        return s
    s = str(s)
    if s in EN:
        return EN[s]
    if re.search(r"[가-힣]", s):
        MISSING.add(s)
    return s


def name_of(p) -> str:
    """사람 이름: 한국어 페이지는 한글, 영문 페이지는 영문 이름"""
    if L == "en":
        return p.get("name_en") or tr(p.get("name_ko")) or ""
    return p.get("name_ko") or p.get("name_en") or ""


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
def topic_title(t) -> str:
    return t["title_en"] if L == "en" else t["title"]


def nav_list():
    return [
        ("index.html", "Home"),
        ("members.html", "Members", [("professor.html", "Professor", "교수"), ("members.html", "Members", "구성원"), ("alumni.html", "Alumni", "졸업생")]),
        # Research 는 눌러서 카드 목록 페이지로 가고, ▾ 하위 메뉴에서 각 분야 상세 페이지로 바로 이동한다
        ("research.html", "Research", [(f"research/{t['slug']}.html", topic_title(t), "") for t in TOPICS], "link"),
        ("publications.html", "Publications"),
        ("awards.html", "News", [("awards.html", "Awards", "수상"), ("conferences.html", "Conferences &amp; Seminars", "학회 및 세미나 발표"), ("events.html", "Events", "연구실 행사")]),
    ]


# ───────── 첫 화면 인트로 (메인 페이지, 브라우저 탭마다 처음 한 번) ─────────
# 시간 흐름은 전부 CSS(style.css 'v11 인트로')에 있어서 JS 가 실패해도 저절로 사라진다.
# main.js 는 클릭/키로 건너뛰기와 정리만 한다. '움직임 줄이기' 설정 사용자에게는 나오지 않는다.
INTRO_HEAD = """<script>try{if(!sessionStorage.getItem('amhl-intro')&&!matchMedia('(prefers-reduced-motion: reduce)').matches){document.documentElement.classList.add('intro');sessionStorage.setItem('amhl-intro','1')}}catch(e){}</script>
"""


# ───────── 학교 도메인 frame 안의 휴대폰 화면 ─────────
# hydro.inha.ac.kr 은 이 사이트를 frameset 으로 감싸서 보여 준다 (학교 보안 정책상 CNAME 불가).
# 바깥 frameset 페이지에 viewport 설정이 없으면 휴대폰에서도 frame 폭이 약 980px 이 되어
# PC 화면이 작게 축소돼 보인다. 그래서 frame 안 + 화면이 좁은 기기일 때만:
#   1) style.css 의 폭 조건(min/max-width)과 vw·vh 단위를 frame 크기 대신 실제 화면 크기 기준으로 다시 계산하고
#   2) 페이지 전체를 (frame 폭 / 화면 폭) 배로 확대(CSS zoom)해 frame 을 꽉 채운다.
# 결과: 주소창은 hydro.inha.ac.kr 그대로, 휴대폰에서는 모바일 레이아웃이 정상 크기로 보인다.
# github.io 로 직접 들어오거나 PC 에서는 아무 일도 하지 않는다. style.css 를 불러온 바로 뒤에 둬야 한다.
# (main.js 의 화면 폭 판단은 window.amhlWidth 를 먼저 본다.)
FRAME_FIX = r"""<script>(function(){try{if(window.top===window.self)return}catch(e){}
var d=document.documentElement,M=null,V=null;
function walk(l){for(var j=0;j<l.length;j++){var r=l[j];
if(r.media&&/width/.test(r.media.mediaText))M.push([r.media,r.media.mediaText]);
if(r.style)for(var k=0;k<r.style.length;k++){var p=r.style[k],v=r.style.getPropertyValue(p);
if(/[\d.]v[wh]\b/.test(v))V.push([r.style,p,v,r.style.getPropertyPriority(p)])}
if(r.cssRules)walk(r.cssRules)}}
function grab(){M=[];V=[];for(var i=0;i<document.styleSheets.length;i++){var s=document.styleSheets[i];
if(!s.href||s.href.indexOf('assets/style.css')<0)continue;try{walk(s.cssRules)}catch(e){}}}
function fit(){if(!M||!M.length)grab();var sw=screen.width,sh=screen.height,
W=innerHeight>=innerWidth?Math.min(sw,sh):Math.max(sw,sh),on=W>0&&W<900&&innerWidth>W*1.15,z=innerWidth/W,H=innerHeight/z,i,t;
for(i=0;i<M.length;i++){t=M[i][1];if(on)t=t.replace(/\((min|max)-width:\s*([\d.]+)px\)/g,function(m,k,v){
return(k==='max'?W<=+v:W>=+v)?'(min-width: 0px)':'(max-width: 0px)'});if(M[i][0].mediaText!==t)M[i][0].mediaText=t}
for(i=0;i<V.length;i++){t=V[i][2];if(on)t=t.replace(/([\d.]+)v([wh])\b/g,function(m,n,u){return(n*(u==='w'?W:H)/100).toFixed(2)+'px'});
V[i][0].setProperty(V[i][1],t,V[i][3])}
d.style.zoom=on?z:'';d.style.webkitTextSizeAdjust=d.style.textSizeAdjust=on?'100%':'';
d.classList.toggle('framed-mobile',on);window.amhlWidth=on?W:0}
fit();addEventListener('resize',fit);addEventListener('load',function(){if(!M.length){M=null;fit()}})})();</script>
"""


def intro_html(rel: str = "") -> str:
    return f"""<div class="intro-overlay" aria-hidden="true">
  <div class="intro-inner">
    <div class="intro-logo"><img src="{A}{rel}assets/logo-mark.svg" alt=""><span class="intro-shine"></span></div>
    <div class="intro-name">{e(SITE['name_en'])}</div>
    <div class="intro-ko">{e(tx(SITE['name_ko'], SITE['university_en']))}</div>
  </div>
  <svg class="intro-waves" viewBox="0 0 1440 220" preserveAspectRatio="none">
    <path class="iw iw1" d="M0 120 C 180 60 360 180 540 120 S 900 60 1080 120 S 1350 170 1440 110"/>
    <path class="iw iw2" d="M0 150 C 200 100 380 200 600 150 S 960 100 1160 150 S 1380 190 1440 150"/>
    <path class="iw-fill" d="M0 170 C 220 130 420 215 660 170 S 1020 130 1240 170 S 1400 200 1440 180 V220 H0 Z"/>
  </svg>
  <span class="intro-skip">{tx("클릭하면 건너뜁니다", "Click to skip")}</span>
</div>
"""


def og_tags(title: str, desc: str, path: str) -> str:
    """링크를 보낼 때 보이는 미리보기 (카카오톡·슬랙 등). 대표 이미지는 assets/og-image.jpg (메인 상단과 같은 그림)."""
    base = str(SITE.get("share_url") or SITE["url"]).rstrip("/")
    url = f"{base}/" + ("en/" if L == "en" else "") + ("" if path == "index.html" else path)
    img = f"{base}/assets/og-image.jpg?v={hashlib.md5((ROOT / 'assets/og-image.jpg').read_bytes()).hexdigest()[:8]}"
    return "\n".join([
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{e(SITE["name_en"])}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:url" content="{e(url)}">',
        f'<meta property="og:locale" content="{"en_US" if L == "en" else "ko_KR"}">',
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
                 f'<button type="button" class="nav-drop" aria-expanded="false" aria-haspopup="true" aria-label="{label} {tx("하위 메뉴", "submenu")}">{caret}</button></span>')
        else:
            a = f'<button type="button" class="nav-parent nav-drop{" active" if on else ""}" aria-expanded="false" aria-haspopup="true">{label}{caret}</button>'
        items = "".join(f'<a href="{rel}{h}"{" class=on aria-current=page" if h == active else ""}>{l}</a>' for h, l, k in sub)
        return f'<div class="nav-group">{a}<div class="nav-sub">{items}</div></div>'
    nav = "".join(nav_item(i) for i in nav_list())
    # 한/영 전환: 같은 페이지의 다른 언어판으로 (한국어 = 루트, 영어 = en/)
    other = f"{rel}../{active}" if L == "en" else f"{rel}en/{active}"
    other = other.replace("index.html", "") or "./"
    toggle = (f'<div class="lang-toggle" role="group" aria-label="Language">'
              f'<a href="{other if L == "en" else "#"}" lang="ko" hreflang="ko"{" class=on aria-current=true" if L == "ko" else ""}>KO</a>'
              f'<a href="{other if L == "ko" else "#"}" lang="en" hreflang="en"{" class=on aria-current=true" if L == "en" else ""}>EN</a></div>')
    c = SITE["contact"]
    full_title = f"{title} | {SITE['name_en']}" if title else f"{SITE['name_en']} | {tx(SITE['name_ko'], 'Inha University')}"
    return f"""<!DOCTYPE html>
<html lang="{L}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(desc or tx(SITE['tagline'], SITE['tagline_en']))}">
{og_tags(full_title, desc or tx(SITE['name_ko'] + ' · ' + SITE['university'], SITE['university_en']), active)}
<link rel="alternate" hreflang="{'ko' if L == 'en' else 'en'}" href="{other}">
<link rel="preconnect" href="https://cdn.jsdelivr.net">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="{A}{rel}assets/style.css?v={ASSET_V}">
{FRAME_FIX}<link rel="icon" href="{A}{rel}assets/favicon.svg" type="image/svg+xml">
{INTRO_HEAD if active == "index.html" else ""}</head>
<body>
{intro_html(rel) if active == "index.html" else ""}<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{rel}index.html">
      <img class="brand-logo" src="{A}{rel}assets/logo-mark.svg" alt="{e(SITE['short'])}" width="96" height="20">
      <span class="brand-text"><strong>{e(SITE['name_en'])}</strong><small>{e(tx(SITE['name_ko'], 'Inha University'))}</small></span>
    </a>
    <div class="header-right">
      <nav class="site-nav">{nav}</nav>
      {toggle}
      <button class="nav-toggle" aria-label="{tx('메뉴 열기', 'Open menu')}" aria-expanded="false"><span></span><span></span><span></span></button>
    </div>
  </div>
</header>
<main>
{body}
</main>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div class="footer-id">
      <a class="footer-univ" href="https://www.inha.ac.kr/" target="_blank" rel="noopener"><img src="{A}{rel}assets/img/inha-logo-white.png" alt="인하대학교 INHA UNIVERSITY" width="886" height="251"></a>
      <div class="footer-lab"><div class="footer-brand">{e(SITE['name_en'])}</div>
      <div class="muted">{e(tx(SITE['university'], SITE['university_en']))}</div></div>
    </div>
    <div class="footer-contact">
      <div>{e(tx(c['address'], c.get('address_en') or c['address']))}</div>
      <div>Tel. {e(c['phone'])} · <a href="mailto:{e(c['email'])}">{e(c['email'])}</a></div>
    </div>
  </div>
  <div class="wrap footer-bottom muted">© {dt.date.today().year} {e(SITE['name_en'])} · Publications auto-synced from OpenAlex · Last update {UPDATED}</div>
</footer>
<script src="{A}{rel}assets/main.js?v={ASSET_V}" defer></script>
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
        f'<a class="chip" href="{rel}research/{t}.html">{e(topic_title(TOPIC_BY_SLUG[t]))}</a>'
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
    n = name_of(p) or "?"
    if L == "en":
        return "".join(w[0] for w in re.split(r"[\s-]+", n) if w)[:2].upper()
    return n[1:] if len(n) == 3 and re.match(r"[가-힣]", n) else n[:2]


def avatar(p, rel=""):
    if p.get("photo"):
        f = ROOT / p["photo"]
        v = f"?v={hashlib.md5(f.read_bytes()).hexdigest()[:8]}" if f.exists() else ""  # 사진을 바꾸면 주소가 바뀌어 옛 사진이 캐시에 남지 않는다
        return f'<img class="avatar" src="{A}{rel}{e(p["photo"])}{v}" alt="{e(name_of(p))}" loading="lazy">'
    return f'<div class="avatar avatar-ph" aria-hidden="true">{e(initials(p))}</div>'


def wave_svg():
    return """<svg class="hero-waves" viewBox="0 0 1440 320" preserveAspectRatio="none" aria-hidden="true">
<path class="w1" d="M0,192 C180,140 360,240 540,208 C720,176 900,96 1080,128 C1260,160 1350,224 1440,208 L1440,320 L0,320Z"/>
<path class="w2" d="M0,240 C200,200 400,280 640,250 C880,220 1040,170 1240,200 C1340,215 1400,240 1440,236 L1440,320 L0,320Z"/>
<path class="w3" d="M0,280 C240,260 480,300 720,284 C960,268 1200,250 1440,272 L1440,320 L0,320Z"/>
</svg>"""


# ───────── 페이지들 ─────────
def write(path: str, html_text: str):
    f = OUTL / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(html_text, encoding="utf-8")


def lab_photos_html():
    """메인 '함께 연구하는 사람들' 사진 슬라이드 (site.yml lab_photos). JS 가 없으면 첫 장만 보인다."""
    ph = SITE.get("lab_photos") or [{"src": "assets/img/lab/lab-group.jpg", "caption": ""}]
    alt = tx("응용해양유체역학 연구실 구성원", "Members of the Applied Marine Hydrodynamics Lab")
    imgs = "".join(
        f'<figure class="lab-slide{" on" if i == 0 else ""}"><img src="{A}{e(p["src"])}" alt="{e(alt)} — {e(tr(p.get("caption", "")))}" loading="lazy"'
        + (f' style="object-position:{e(p["pos"])}"' if p.get("pos") else "")
        + ">" + (f"<figcaption>{e(tr(p['caption']))}</figcaption>" if p.get("caption") else "") + "</figure>"
        for i, p in enumerate(ph))
    dots = "" if len(ph) < 2 else '<div class="lab-dots">' + "".join(
        f'<button type="button" aria-label="{tx(f"{i + 1}번째 사진", f"Photo {i + 1}")}"{" class=on" if i == 0 else ""}></button>' for i in range(len(ph))) + "</div>"
    arrows = "" if len(ph) < 2 else (f'<button type="button" class="lab-arrow lab-prev" aria-label="{tx("이전 사진", "Previous photo")}">‹</button>'
                                     f'<button type="button" class="lab-arrow lab-next" aria-label="{tx("다음 사진", "Next photo")}">›</button>')
    return f'<div class="lab-photo lab-rotator">{imgs}{arrows}{dots}</div>'


def build_index():
    # 최근 논문 5편. 소식 개수(N_FEED)는 논문 5편과 세로 길이가 비슷하도록 맞춘 값
    N_FEED = 8
    recent = PUBS[:5]
    # 학회·세미나는 news.yml 에 date 가 적힌 항목만 나온다. 날짜는 왼쪽에 따로 나오므로 설명(text)의 날짜 부분은 뺀다
    no_date = lambda s: " · ".join(x for x in str(s or "").split(" · ") if not re.fullmatch(r"\d{4}\.[\d.–-]+|[A-Z][a-z]{2} [\d–-]+, \d{4}", x))  # noqa: E731
    feed = sorted(
        [{"date": str(a["date"]), "tag": "Award", "title": tr(a["title"]), "sub": tr(a.get("who", "")), "href": f"awards.html#{news_anchor('award', a)}"} for a in NEWS.get("awards", [])]
        + [{"date": str(v["date"]), "tag": "Event", "title": tr(v["title"]), "sub": tr(v.get("text", "")), "href": f"events.html#{news_anchor('event', v)}"} for v in NEWS.get("events", [])]
        + [{"date": str(c["date"]), "tag": c.get("tag", "Conference"), "title": tr(c["title"]), "sub": no_date(tr(c.get("text", ""))), "href": f"conferences.html#{news_anchor('conf', c)}"} for c in NEWS.get("conferences", []) if c.get("date")],
        key=lambda x: x["date"], reverse=True)[:N_FEED]

    topics = "".join(f"""<a class="topic-card" href="research/{t['slug']}.html">
  <div class="topic-icon">{icon_svg(t.get('icon', ''))}</div>
  <h3>{e(topic_title(t))}</h3>{'' if L == 'en' else f'<div class="topic-en">{e(t["title_en"])}</div>'}
  <span class="topic-count">{sum(1 for p in PUBS if t['slug'] in p['topics'])} papers →</span>
</a>""" for t in TOPICS if t.get("home", True))
    latest = PUBS[0] if PUBS else None
    hero_card = f"""<a class="hero-card" href="publications.html">
      <div class="hero-card-tag"><span class="pulse"></span>Latest publication · {tx('자동 업데이트', 'auto-updated')}</div>
      <div class="hero-card-title">{e(latest['title'])}</div>
      <div class="hero-card-meta">{e(latest.get('venue'))} · {e(latest.get('date') or latest.get('year'))}</div>
    </a>""" if latest else ""
    c = SITE["contact"]
    body = f"""
<section class="hero">
  <div class="wrap hero-inner">
    <div class="hero-text">
    <div class="eyebrow light">{e(SITE['university_en'])}</div>
    <h1>{e(SITE['name_en'])}</h1>
    <p class="hero-ko">{e(tx(SITE['name_ko'], 'Inha University, Incheon, Korea'))}</p>
    </div>
    {hero_card}
  </div>
  {wave_svg()}
</section>


<section class="section wrap">
  <div class="section-head"><div><div class="eyebrow">Research</div><h2>{tx('연구 분야', 'Research Areas')}</h2></div><a class="more" href="research.html">{tx('전체 보기 →', 'View all →')}</a></div>
  <div class="topic-grid">{topics}</div>
</section>

<section class="section wrap lab-band">
  {lab_photos_html()}
  <div>
    <div class="eyebrow">Our Lab</div>
    <h2>{tx('함께 연구하는 사람들', 'People')}</h2>
    <p class="muted">{tx('박사 연구원과 석사과정·학부 연구생이 수치해석 코드 개발부터 조파수조 실험까지 함께 수행합니다. 연구실을 거쳐 간 졸업생들은 조선·해양 산업과 연구기관에서 활약하고 있습니다.',
                         'Our postdoctoral researcher, M.S. students and undergraduate researchers work together on everything from developing numerical codes to wave-tank experiments. Our alumni are active in the shipbuilding and offshore industries and in research institutes.')}</p>
    <a class="btn btn-dark" href="members.html">{tx('구성원 보기', 'Meet the members')}</a>
  </div>
</section>

<section class="section section-alt"><div class="wrap two-col">
  <div>
    <div class="section-head"><div><div class="eyebrow">Recent Publications</div><h2>{tx('최근 논문', 'Recent Papers')}</h2></div><a class="more" href="publications.html">{tx('전체 →', 'All →')}</a></div>
    <ul class="pub-list compact">{''.join(pub_item(p) for p in recent)}</ul>
  </div>
  <div>
    <div class="section-head"><div><div class="eyebrow">News</div><h2>{tx('소식', 'News')}</h2></div><a class="more" href="awards.html">{tx('전체 →', 'All →')}</a></div>
    <ul class="feed">{''.join(f'<li><a class="feed-link" href="{f["href"]}"><time>{e(f["date"].replace("-", "."))}</time><span class="tag tag-{f["tag"].lower()}">{f["tag"]}</span><div><div class="feed-title">{e(f["title"])}</div>{f"<div class=muted>{e(f['sub'])}</div>" if f["sub"] else ""}</div><span class="feed-go" aria-hidden="true">→</span></a></li>' for f in feed)}</ul>
  </div>
</div></section>

<section class="section wrap contact-band">
  <div>
    <div class="eyebrow">Contact</div>
    <h2>{tx('연구실에 관심이 있으신가요?', 'Interested in our lab?')}</h2>
    <p class="muted">{tx('대학원 진학·학부 연구생·공동연구 문의를 환영합니다.', 'We welcome inquiries about graduate admission, undergraduate research and collaboration.')}</p>
  </div>
  <div class="contact-box">
    <div><span class="muted">Address</span>{e(tx(c['address'], c.get('address_en') or c['address']))}</div>
    <div><span class="muted">Phone</span>{e(tx(c['phone'], '+82-32-860-7348' if c['phone'] == '032-860-7348' else c['phone']))}</div>
    <div><span class="muted">Email</span><a href="mailto:{e(c['email'])}">{e(c['email'])}</a></div>
  </div>
</section>"""
    write("index.html", page("", body, "index.html"))


def member_pubs_html(p) -> str:
    """구성원 카드 아래 '논문 N편' 접이식 목록. 저자 표기가 name_en·aliases 와 같은 논문을 찾는다.
    이름이 같은 다른 사람의 논문은 members.yml 의 not_my_papers: [DOI, ...] 로 뺀다."""
    keys = {name_key(n) for n in [p.get("name_en"), *(p.get("aliases") or [])] if n}
    skip = {d.lower() for d in (p.get("not_my_papers") or [])}
    mine = [x for x in PUBS if (x.get("doi") or "").lower() not in skip and any(name_key(a) in keys for a in x.get("authors", []))]
    if not mine:
        return ""
    mine.sort(key=lambda x: str(x.get("date") or x.get("year") or ""), reverse=True)
    items = []
    for x in mine:
        t = e(x["title"])
        t = f'<a href="https://doi.org/{e(x["doi"])}" target="_blank" rel="noopener">{t}</a>' if x.get("doi") else t
        badge = f'<span class="badge badge-{e(x["index"].lower())}">{e(x["index"])}</span>' if x.get("index") else ""
        if x.get("kind") == "conference":
            badge += '<span class="badge badge-conf">Conference</span>'
        items.append(f'<li><div class="mp-title">{t}</div><div class="mp-meta">{badge}<i>{e(x.get("venue"))}</i> ({e(x.get("year"))})</div></li>')
    n = len(mine)
    return (f'<details class="member-pubs"><summary>{tx(f"논문 {n}편", f"{n} publication" + ("s" if n > 1 else ""))}</summary>'
            f'<ol>{"".join(items)}</ol></details>')


def build_members():
    P = PROF
    links = "".join(f'<a class="chip" href="{e(u)}" target="_blank" rel="noopener">{e(k)} ↗</a>' for k, u in (P.get("links") or {}).items() if u)
    tl = lambda items: "".join(f'<li><span class="tl-period">{e(i["period"])}</span><span>{e(tr(i["text"]))}</span></li>' for i in items)  # noqa: E731
    p_name = (f'{e(P["name_ko"])} <span class="muted">{e(P["name_en"])}</span>' if L == "ko"
              else f'{e(P["name_en"])} <span class="muted">{e(P["name_ko"])}</span>')
    prof = f"""<section class="section wrap">
  <div class="prof">
    <div class="prof-side">
      {avatar(P).replace('class="avatar', 'class="avatar avatar-lg')}
      <h2>{p_name}</h2>
      <div class="muted">{e(tx(P['title'], P.get('title_en') or P['title']))}</div>
      <ul class="kv">
        <li><span>Office</span>{e(tr(P.get('office')))}</li>
        <li><span>Phone</span>{e(P.get('phone'))}</li>
        <li><span>Email</span><a href="mailto:{e(P.get('email'))}">{e(P.get('email'))}</a></li>
      </ul>
      <div class="chips">{links}</div>
    </div>
    <div class="prof-main">
      <h3>{tx('연구 분야', 'Research Interests')}</h3><div class="chips">{''.join(f'<span class="chip plain">{e(tr(i))}</span>' for i in P.get('interests', []))}</div>
      <h3>{tx('학력', 'Education')}</h3><ul class="timeline">{tl(P.get('education', []))}</ul>
      <h3>{tx('경력', 'Career')}</h3><ul class="timeline">{tl(P.get('career', []))}</ul>
    </div>
  </div>
</section>"""

    def member_name(p):
        if L == "en":
            return f'{e(name_of(p))} <span class="muted">{e(p["name_ko"])}</span>'
        return f'{e(p["name_ko"])} <span class="muted">{e(p.get("name_en"))}</span>'

    cur = ""
    for g in MEMBERS.get("current", []):
        cards = "".join(f"""<article class="member">
  {avatar(p)}
  <div>
    <h4>{member_name(p)}</h4>
    <div class="member-degree">{e(tr(p.get('degree')))}</div>
    {f'<div class="member-thesis">“{e(tr(p["thesis"]))}”</div>' if p.get('thesis') else ''}
    <div class="chips">{''.join(f'<span class="chip plain sm">{e(tr(i))}</span>' for i in p.get('interests', []) or [])}</div>
    {f'<a class="member-email" href="mailto:{e(p["email"])}">{e(p["email"])}</a>' if p.get('email') else ''}
    {member_pubs_html(p)}
  </div>
</article>""" for p in g["people"])
        cur += f'<h3 class="group-title">{e(g["group"])}<span class="count">{len(g["people"])}</span></h3><div class="member-grid">{cards}</div>'

    alum = ""
    for g in MEMBERS.get("alumni", []):
        rows = "".join(
            f'<tr><td class="nowrap"><div class="alum-name">{avatar(p).replace('class="avatar', 'class="avatar avatar-sm')}<b>{e(name_of(p))}</b></div></td><td class="nowrap muted">{e(p.get("graduated")) or "—"}</td><td>{e(tr(p.get("thesis"))) or "<span class=muted>—</span>"}{member_pubs_html(p)}</td></tr>'
            for p in sorted(g["people"], key=lambda x: str(x.get("graduated") or "9999"), reverse=True))
        alum += f'<h3 class="group-title">{e(g["group"])}<span class="count">{len(g["people"])}</span></h3><div class="table-wrap"><table class="alumni"><thead><tr><th>{tx("이름", "Name")}</th><th>{tx("졸업", "Graduated")}</th><th>{tx("학위논문", "Thesis")}</th></tr></thead><tbody>{rows}</tbody></table></div>'

    n_cur = sum(len(g["people"]) for g in MEMBERS.get("current", []))
    n_alum = sum(len(g["people"]) for g in MEMBERS.get("alumni", []))
    pages = [
        ("professor.html", "Professor", "Professor", tx("지도교수", "Professor"),
         "", prof),
        ("members.html", "Members", "Members", tx("구성원", "Members"),
         "",
         f'<section class="section"><div class="wrap">{cur}</div></section>'),
        ("alumni.html", "Alumni", "Alumni", tx("졸업생", "Alumni"),
         "",
         f'<section class="section wrap">{alum}</section>'),
    ]
    redirect = """<script>(function(){var h=location.hash;if(h==='#professor')location.replace('professor.html');else if(h==='#alumni')location.replace('alumni.html');})();</script>"""
    for href, title, eyebrow, h1, lead, content in pages:
        body = page_head(eyebrow, h1, lead) + content + (redirect if href == "members.html" else "")
        write(href, page(title, body, href))


def media(src, rel="", alt="", cls=""):
    """이미지 / GIF / mp4 공통 출력. mp4 는 같은 이름의 .jpg 를 포스터로 사용."""
    c = f' class="{cls}"' if cls else ""
    if src.endswith(".mp4"):
        poster = src[:-4] + ".jpg"
        # 자동 재생은 main.js 가 맡는다: 화면에 보일 때만 재생, '동작 줄이기' 설정이면 멈춘 채 재생 버튼 표시
        return f'<video{c} src="{A}{rel}{e(src)}" poster="{A}{rel}{e(poster)}" data-autoplay muted loop playsinline preload="metadata" aria-label="{e(alt)}"></video>'
    return f'<img{c} src="{A}{rel}{e(src)}" alt="{e(alt)}" loading="lazy" data-zoom>'


def credit_html(doi, lic):
    """논문 그림 출처 표기: 출처: 제1저자 외 (연도), 학술지 · 라이선스 (DOI 링크). doi 는 publications.json 에서 찾는다."""
    if not doi:
        return ""
    p = next((x for x in PUBS if (x.get("doi") or "").lower() == str(doi).lower()), None)
    if p:
        au = p.get("authors") or []
        first = au[0] if au else ""
        who = first + (tx(" 외", " et al.") if len(au) > 1 else "")
        ref = f'{e(who)} ({e(p.get("year"))}), <i>{e(p.get("venue"))}</i>'
    else:
        ref = e(doi)
    lic = f" · {e(lic)}" if lic else ""
    return f'<span class="fig-credit">{tx("출처", "Source")}: <a href="https://doi.org/{e(doi)}" target="_blank" rel="noopener">{ref}</a>{lic}</span>'


def topic_image(t, rel=""):
    if t.get("image"):
        return f'<div class="fig-frame">{media(t["image"], rel, topic_title(t))}</div>'
    return f'<div class="img-ph">{icon_svg(t.get("icon", ""))}</div>'


def build_research():
    cards = "".join(f"""<a class="research-card" id="{t['slug']}" href="research/{t['slug']}.html">
  <div class="research-img">{topic_image(t)}</div>
  <div class="research-body">
    {'' if L == 'en' else f'<div class="topic-en">{e(t["title_en"])}</div>'}
    <h3>{e(topic_title(t))}</h3>
    <p>{e(tr(t['summary']))}</p>
    <span class="topic-count">{tx(f"관련 논문 {sum(1 for p in PUBS if t['slug'] in p['topics'])}편 →", f"{sum(1 for p in PUBS if t['slug'] in p['topics'])} papers →")}</span>
  </div>
</a>""" for t in TOPICS)
    body = page_head("Research", tx("연구 분야", "Research Areas")) + f'<section class="section wrap"><div class="research-grid">{cards}</div></section>'
    write("research.html", page("Research", body, "research.html"))

    for i, t in enumerate(TOPICS):
        pubs = [p for p in PUBS if t["slug"] in p["topics"]]
        others = "".join(f'<a class="chip" href="{o["slug"]}.html">{e(topic_title(o))}</a>' for o in TOPICS if o is not t)
        keys = [p for p in pubs if p["kind"] == "journal"][:3]
        key_pubs = (f'<section class="section wrap key-sec"><h3>{tx("대표 논문", "Key Papers")} <span class="muted small">{tx("최근 학술지 논문", "recent journal papers")}</span></h3><div class="key-pubs">'
                    + "".join(f'<a class="key-pub" href="https://doi.org/{e(p["doi"])}" target="_blank" rel="noopener"><span class="key-year">{e(p.get("year"))}</span><span class="key-title">{e(p["title"])}</span><span class="key-venue">{e(p.get("venue"))}</span></a>' if p.get("doi") else f'<div class="key-pub"><span class="key-year">{e(p.get("year"))}</span><span class="key-title">{e(p["title"])}</span><span class="key-venue">{e(p.get("venue"))}</span></div>' for p in keys)
                    + '</div></section>') if keys else ""
        gal = t.get("gallery") or []
        gallery = (f'<section class="section wrap gallery-sec"><h3>{tx("연구 결과", "Results")}</h3><div class="gallery">'
                   + "".join(f'<figure>{media(g["src"], "../", tr(g.get("caption", "")))}<figcaption>{e(tr(g.get("caption")))}{credit_html(g.get("source"), g.get("license"))}</figcaption></figure>' for g in gal)
                   + '</div></section>') if gal else ""
        body = f"""<section class="page-head"><div class="wrap">
  <a class="back" href="../research.html">← {tx("연구 분야", "Research Areas")}</a>
  <div class="eyebrow">{e(tx(t['title_en'], 'Research'))}</div>
  <h1>{e(topic_title(t))}</h1>
  <p class="lead">{e(tr(t['summary']))}</p>
</div></section>
<section class="section wrap research-detail">
  <div class="research-img large">{topic_image(t, '../')}{credit_html(t.get("image_source"), t.get("image_license"))}</div>
  <div>
    <h3>{tx("주요 연구 내용", "Research Topics")}</h3>
    <ul class="checks">{''.join(f'<li>{e(tr(x))}</li>' for x in t.get('points', []))}</ul>
  </div>
</section>
{gallery}
{key_pubs}
<section class="section section-alt"><div class="wrap">
  <div class="section-head"><div><div class="eyebrow">Publications</div><h2>{tx("관련 논문", "Related Papers")} <span class="count">{len(pubs)}</span></h2></div><span class="auto-note">● {tx("자동 업데이트", "Auto-updated")} · {UPDATED}</span></div>
  <ul class="pub-list">{''.join(pub_item(p, '../') for p in pubs) or f'<li class="muted">{tx("아직 분류된 논문이 없습니다.", "No papers classified yet.")}</li>'}</ul>
</div></section>
<section class="section wrap"><h3>{tx("다른 연구 분야", "Other Research Areas")}</h3><div class="chips">{others}</div></section>"""
        write(f"research/{t['slug']}.html", page(topic_title(t), body, f"research/{t['slug']}.html", rel="../", desc=tr(t["summary"])))


def build_publications():
    by_year = defaultdict(list)
    for p in PUBS:
        by_year[p.get("year") or 0].append(p)
    years = sorted(by_year, reverse=True)
    groups = "".join(
        f'<div class="year-group" data-year-group="{y}"><h3 class="year">{y}<span class="count">{len(by_year[y])}</span></h3><ul class="pub-list">{"".join(pub_item(p) for p in by_year[y])}</ul></div>'
        for y in years)
    topic_opts = "".join(f'<button class="chip" data-filter-topic="{t["slug"]}">{e(topic_title(t))}</button>' for t in TOPICS)
    n_j = sum(1 for p in PUBS if p["kind"] == "journal")
    n_c = sum(1 for p in PUBS if p["kind"] == "conference")
    body = page_head("Publications", tx("논문", "Publications")) + f"""
<section class="section wrap">
  <div class="filters">
    <div class="seg" role="tablist">
      <button class="active" data-filter-kind="">{tx("전체", "All")} <span>{len(PUBS)}</span></button>
      <button data-filter-kind="journal">Journal <span>{n_j}</span></button>
      <button data-filter-kind="conference">Conference <span>{n_c}</span></button>
    </div>
    <div class="seg">
      <button class="active" data-filter-index="">All</button>
      <button data-filter-index="SCIE">SCI(E)</button>
      <button data-filter-index="KCI">KCI</button>
    </div>
    <input class="search" type="search" placeholder="{tx("제목, 저자, 학술지 검색", "Search title, author, journal")}" aria-label="{tx("논문 검색", "Search papers")}">
  </div>
  <div class="chips topic-filter"><button class="chip active" data-filter-topic="">{tx("전체 분야", "All areas")}</button>{topic_opts}</div>
  <p class="result-count muted"></p>
  <div class="pub-groups">{groups}</div>
</section>"""
    write("publications.html", page("Publications", body, "publications.html"))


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
            srcs = e(json.dumps([A + g for g in gallery], ensure_ascii=False))
            pic = (f'<div class="card-img has-gallery"><img src="{A}{e(img)}" alt="{e(title)}" loading="lazy" data-zoom data-gallery="{srcs}">'
                   f'<span class="gal-count">{tx(f"사진 {len(gallery)}장", f"{len(gallery)} photos")}</span></div>')
        elif img:
            pic = f'<div class="card-img">{media(img, alt=title)}</div>'
        else:
            pic = '<div class="card-img card-img-ph"></div>'
        return f'<article class="news-card"{f' id="{aid}"' if aid else ""}>{pic}<div class="news-body"><time>{when}</time><h4>{e(title)}</h4>{f"<p class=muted>{e(sub)}</p>" if sub else ""}</div></article>'

    awards = "".join(card(a.get("image"), d(a["date"]), tr(a["title"]), tr(a.get("who", "")), a.get("gallery"), news_anchor("award", a)) for a in aw)
    events = "".join(card(v.get("image"), d(v["date"]), tr(v["title"]), tr(v.get("text", "")), v.get("gallery"), news_anchor("event", v)) for v in ev)
    with_img = [c for c in cf if c.get("image")]
    no_img = [c for c in cf if not c.get("image")]
    confs = "".join(card(c["image"], str(c["year"]), tr(c["title"]), tr(c.get("text", "")), c.get("gallery"), news_anchor("conf", c)) for c in with_img)
    rest = ""
    if no_img:
        chips = "".join(f'<span class="chip plain">{c["year"]} {e(tr(c["title"]))}</span>' for c in no_img)
        rest = f'<div class="conf-rest"><span class="muted">{tx("그 밖의 참석 학회", "Other conferences attended")}</span><div class="chips">{chips}</div></div>'
    # 수상 · 학회 및 세미나 발표 · 연구실 행사는 각각 다른 페이지 (상단 메뉴 News ▾)
    pages = [
        ("awards.html", "Awards", "Awards", tx("수상", "Awards"), tx("연구실 구성원의 수상 소식입니다.", "Awards received by lab members."),
         f'<section class="section wrap"><div class="card-grid">{awards}</div></section>'),
        ("conferences.html", "Conferences & Seminars", "Conferences & Seminars", tx("학회 및 세미나 발표", "Conference & Seminar Presentations"), tx("국내외 학회와 세미나 발표 소식입니다. 사진을 누르면 크게 볼 수 있습니다.", "News on presentations at domestic and international conferences and seminars. Click a photo to enlarge."),
         f'<section class="section wrap"><div class="card-grid">{confs}</div>{rest}</section>'),
        ("events.html", "Events", "Events", tx("연구실 행사", "Lab Events"), tx("MT, 견학, 등산 등 연구실 행사 소식입니다.", "Lab retreats, company visits, hikes and other lab events."),
         f'<section class="section wrap"><div class="card-grid">{events}</div></section>'),
    ]
    for href, title, eyebrow, h1, lead, content in pages:
        write(href, page(title, page_head(eyebrow, h1, lead) + content, href))
    if L == "en":
        return
    # 옛 주소 news.html(#awards/#conferences/#events) 는 새 페이지로 넘긴다
    (OUT / "news.html").write_text(
        """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>News</title>
<script>var h=location.hash;location.replace(h==='#conferences'?'conferences.html':h==='#events'?'events.html':'awards.html');</script>
<meta http-equiv="refresh" content="0;url=awards.html"></head><body><a href="awards.html">소식 페이지로 이동</a></body></html>""",
        encoding="utf-8")


def build_404():
    """없는 주소로 들어왔을 때 보이는 페이지 (GitHub Pages·Cloudflare Pages 모두 루트의 404.html 을 쓴다).
    어느 깊이의 주소에서든 보여야 하므로 링크를 사이트 루트 기준("/")으로 만든다 (계정.github.io 와 학교 도메인 모두 루트에 사이트가 있음)."""
    body = f"""<section class="section wrap notfound">
  <div class="nf-code">404</div>
  <h1>페이지를 찾을 수 없습니다</h1>
  <p class="lead">주소가 바뀌었거나 없는 페이지입니다. 아래에서 원하는 곳으로 이동해 주세요.</p>
  <p class="nf-en" lang="en">Page not found. The address may have changed or the page no longer exists.</p>
  <div class="nf-actions">
    <a class="btn btn-dark" href="/">홈으로</a>
    <a class="btn nf-ghost" href="/research.html">연구 분야</a>
    <a class="btn nf-ghost" href="/publications.html">논문</a>
    <a class="btn nf-ghost" href="/members.html">구성원</a>
    <a class="btn nf-ghost" href="/en/" lang="en">English home</a>
  </div>
</section>"""
    html_text = page("404", body, "404.html", "/", "페이지를 찾을 수 없습니다 · Page not found")
    html_text = html_text.replace('href="/en/404.html"', 'href="/en/"').replace(
        '<meta name="viewport"', '<meta name="robots" content="noindex">\n<meta name="viewport"', 1)
    (OUT / "404.html").write_text(html_text, encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets")
    # 한국어(루트) → 영어(en/) 순서로 같은 함수들을 두 번 돌린다
    global L, A, OUTL
    for L, A, OUTL in (("ko", "", OUT), ("en", "../", OUT / "en")):
        build_index()
        build_members()
        build_research()
        build_publications()
        build_news()
    L, A, OUTL = "ko", "", OUT
    build_404()
    if MISSING:
        print(f"[en] 번역 없음 {len(MISSING)}개 (data/en.yml 에 추가하면 영문 페이지에 반영):")
        for m in sorted(MISSING):
            print("   ", m)
    (OUT / ".nojekyll").write_text("")
    cname = ROOT / "CNAME"
    if cname.exists():
        shutil.copy(cname, OUT / "CNAME")
    print(f"Built {sum(1 for _ in OUT.rglob('*.html'))} pages -> _site/  ({len(PUBS)} publications)")


if __name__ == "__main__":
    main()
