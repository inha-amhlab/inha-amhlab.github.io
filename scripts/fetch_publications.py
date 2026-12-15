"""
교수님 논문을 OpenAlex에서 가져와 data/publications.json 으로 저장합니다.

- GitHub Actions가 매일 자동 실행합니다 (.github/workflows/deploy.yml).
- 직접 실행:  python scripts/fetch_publications.py
- 숨기기 / 분류 수정 / 수동 추가는 data/publications_overrides.yml 에서 합니다.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = DATA / "publications.json"

API = "https://api.openalex.org/works"
FIELDS = ",".join([
    "id", "doi", "title", "publication_year", "publication_date", "type",
    "authorships", "primary_location", "biblio", "abstract_inverted_index",
    "keywords",
])


def load_yaml(name: str):
    with open(DATA / name, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_json(url: str, tries: int = 4):
    req = urllib.request.Request(url, headers={"User-Agent": "lab-website-publication-sync/1.0"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:  # 네트워크 일시 오류 대비
            if i == tries - 1:
                raise
            print(f"  retry ({e})", file=sys.stderr)
            time.sleep(2 * (i + 1))


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def strip_tags(t: str) -> str:
    return re.sub(r"<[^>]+>", "", t or "").strip()


def abstract_text(inv) -> str:
    if not inv:
        return ""
    pos = [(i, w) for w, idx in inv.items() for i in idx]
    return " ".join(w for _, w in sorted(pos))


def fetch_all(author_id: str, from_year: int):
    flt = f"author.id:{author_id},from_publication_date:{from_year}-01-01"
    cursor, works = "*", []
    while cursor:
        q = urllib.parse.urlencode({"filter": flt, "per-page": 200, "cursor": cursor, "select": FIELDS})
        d = get_json(f"{API}?{q}")
        works += d["results"]
        cursor = d["meta"].get("next_cursor")
        if not d["results"]:
            break
    return works


def classify(title: str, body: str, topics: list[dict], max_topics: int = 2) -> list[str]:
    """제목에 나온 키워드는 3점, 초록/키워드에만 나온 키워드는 1점.
    3점 이상인 분야 중 점수 높은 순으로 최대 2개를 고릅니다."""
    title, body = title.lower(), body.lower()
    scored = []
    for order, t in enumerate(topics):
        s = 0
        for k in t.get("keywords", []):
            k = k.lower()
            if k in title:
                s += 3
            elif k in body:
                s += 1
        if s >= 3:
            scored.append((-s, order, t["slug"]))
    return [slug for _, _, slug in sorted(scored)[:max_topics]]


def kind_of(w) -> str:
    src = ((w.get("primary_location") or {}).get("source") or {})
    stype = src.get("type")
    if w.get("type") in ("book-chapter", "book"):
        return "book"
    if stype == "conference" or w.get("type") == "proceedings-article":
        return "conference"
    if stype == "journal" and w.get("type") in ("article", "review", "letter"):
        return "journal"
    return "other"


def main():
    site = load_yaml("site.yml")["publications"]
    topics = load_yaml("research.yml")["topics"]
    ov = load_yaml("publications_overrides.yml")
    hide = {d.lower() for d in ov.get("hide", []) or []}
    hide_titles = {norm_title(t) for t in ov.get("hide_titles", []) or []}
    topic_ov = {k.lower(): v for k, v in (ov.get("topics", {}) or {}).items()}
    index_map = {k.lower(): v for k, v in (ov.get("journal_index", {}) or {}).items()}
    # 저자 이름이 한글로 들어오는 경우(OpenAlex 가 한글 표기를 줄 때) 영문으로 바꿈:
    # members.yml 의 name_ko → name_en 을 자동으로 쓰고, overrides 의 author_names 가 우선한다.
    name_map = {}

    def walk(x):
        if isinstance(x, dict):
            if x.get("name_ko") and x.get("name_en"):
                name_map[str(x["name_ko"])] = str(x["name_en"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(load_yaml("members.yml"))
    name_map.update({str(k): str(v) for k, v in (ov.get("author_names", {}) or {}).items()})

    print(f"Fetching OpenAlex works for {site['openalex_author_id']} ...")
    raw = fetch_all(site["openalex_author_id"], int(site.get("from_year", 2000)))
    print(f"  {len(raw)} records")

    pubs, seen = [], {}
    for w in raw:
        doi = (w.get("doi") or "").replace("https://doi.org/", "").lower()
        title = strip_tags(w.get("title"))
        if not title:
            continue
        key_t = norm_title(title)
        if doi in hide or key_t in hide_titles:
            continue
        kind = kind_of(w)
        if kind == "other":
            continue
        src = ((w.get("primary_location") or {}).get("source") or {})
        venue = src.get("display_name") or ""
        b = w.get("biblio") or {}
        pages = b.get("first_page") or ""
        if b.get("last_page") and b.get("last_page") != pages:
            pages = f"{pages}-{b['last_page']}"
        kw = " ".join(k.get("display_name", "") for k in (w.get("keywords") or []))
        body = f"{abstract_text(w.get('abstract_inverted_index'))} {kw}"
        rec = {
            "id": w["id"].rsplit("/", 1)[-1],
            "doi": doi,
            "title": title,
            "authors": [name_map.get(a["author"]["display_name"], a["author"]["display_name"]) for a in w.get("authorships", [])],
            "year": w.get("publication_year"),
            "date": w.get("publication_date"),
            "venue": venue,
            "volume": b.get("volume") or "",
            "issue": b.get("issue") or "",
            "pages": pages,
            "kind": kind,
            "index": index_map.get(venue.lower(), ""),
            "topics": topic_ov.get(doi) or classify(title, body, topics),
            "source": "openalex",
        }
        # 같은 논문이 여러 번 잡히는 경우(프리프린트 등) 하나만 남김
        prev = seen.get(key_t)
        if prev is not None:
            if pubs[prev]["kind"] != "journal" and kind == "journal":
                pubs[prev] = rec
            continue
        seen[key_t] = len(pubs)
        pubs.append(rec)

    for m in ov.get("manual", []) or []:
        m = dict(m)
        m.setdefault("authors", [])
        m.setdefault("kind", "journal")
        m.setdefault("topics", [])
        m.setdefault("doi", "")
        m["index"] = m.get("index") or index_map.get(m.get("venue", "").lower(), "")
        m["id"] = "manual-" + norm_title(m["title"])[:24]
        m["source"] = "manual"
        if norm_title(m["title"]) not in seen:
            pubs.append(m)

    pubs.sort(key=lambda p: (p.get("date") or f"{p.get('year', 0)}-00-00"), reverse=True)

    unknown = sorted({p["venue"] for p in pubs if p["kind"] == "journal" and not p["index"]})
    if unknown:
        print("\n[참고] SCI/KCI 구분이 없는 학술지 (publications_overrides.yml 의 journal_index 에 추가하세요):")
        for v in unknown:
            print("  -", v)

    OUT.write_text(json.dumps(pubs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nSaved {len(pubs)} publications -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
