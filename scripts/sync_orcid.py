#!/usr/bin/env python3
"""Sync new peer-reviewed publications from ORCID (0000-0002-1674-7796)
into _data/publications.yml and _data/news.yml without overwriting manual fields.

Uses only the public ORCID v3.0 API and Crossref API (100% free, no API keys required).
"""

from __future__ import annotations

import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required. Install with: pip install pyyaml")

ORCID_ID = "0000-0002-1674-7796"
ROOT = Path(__file__).resolve().parent.parent
PUBS_FILE = ROOT / "_data" / "publications.yml"
NEWS_FILE = ROOT / "_data" / "news.yml"
COVERS_FILE = ROOT / "_data" / "covers.yml"
CHAPTERS_FILE = ROOT / "_data" / "book_chapters.yml"

MONTHS = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

# Prefixes or patterns to exclude from peer-reviewed journal articles
SKIP_DOI_PREFIXES = ("10.2139/ssrn.",)
SKIP_WORK_TYPES = {
    "preprint",
    "other",
    "book-chapter",
    "dataset",
    "dissertation-thesis",
    "correction",
    "erratum",
    "corrigendum",
}
SKIP_TITLE_PREFIXES = (
    "front cover:",
    "cover feature:",
    "back cover:",
    "correction:",
    "correction to",
    "corrigendum:",
    "corrigendum to",
    "erratum:",
    "erratum to",
    "author correction:",
    "publisher correction:",
    "addendum:",
)
# Known correction / cover DOIs to never pull into publications or news
SKIP_DOIS = {
    "10.1021/acs.jpcc.5c02312",
    "10.1002/cphc.202200386",
    "10.1002/cphc.202300744",
}


def is_excluded_work(title: str, doi: str = "", work_type: str = "") -> bool:
    if doi and (doi in SKIP_DOIS or any(doi.startswith(p) for p in SKIP_DOI_PREFIXES)):
        return True
    if work_type and work_type.lower() in SKIP_WORK_TYPES:
        return True
    lower = title.lower().strip()
    if any(lower.startswith(p) for p in SKIP_TITLE_PREFIXES):
        return True
    if re.search(r"\b(corrigendum|erratum)\b", lower):
        return True
    return False
USER_AGENT = f"BasilKarimadomSiteSync/1.0 (https://basilkarimadom.github.io; orcid:{ORCID_ID})"


def fetch_json(url: str, accept: str = "application/json") -> dict[str, Any] | None:
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Warning: failed to fetch {url}: {exc}", file=sys.stderr)
        return None


def norm_doi(raw: str | None) -> str:
    if not raw:
        return ""
    doi = raw.strip()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi, flags=re.I)
    return doi.strip().lower()


def clean_text(raw: str | None) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def load_yaml_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []


def extract_known_dois(*lists: list[dict[str, Any]]) -> set[str]:
    known: set[str] = set()
    for items in lists:
        for item in items:
            for key in ("doi", "url", "corrigendum_url"):
                val = item.get(key)
                if isinstance(val, str):
                    d = norm_doi(val)
                    if d and d.startswith("10."):
                        known.add(d)
    return known


def format_date_label(year: int | None, month: int | None) -> str:
    if year and month and 1 <= month <= 12:
        return f"{MONTHS[month]} {year}"
    return str(year) if year else "Recent"


def fetch_crossref_metadata(doi: str) -> dict[str, Any] | None:
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
    data = fetch_json(url)
    if not data or "message" not in data:
        return None
    msg = data["message"]

    title_list = msg.get("title") or []
    title = clean_text(title_list[0]) if title_list else ""

    journal_list = msg.get("container-title") or []
    journal = clean_text(journal_list[0]) if journal_list else ""

    authors_out = []
    for a in msg.get("author") or []:
        given = clean_text(a.get("given"))
        family = clean_text(a.get("family"))
        full = " ".join(p for p in (given, family) if p)
        if full:
            authors_out.append(full)

    # Prefer published-print / published-online / issued
    year = None
    month = None
    for date_key in ("published-print", "published-online", "issued", "published"):
        parts = (msg.get(date_key) or {}).get("date-parts") or []
        if parts and parts[0]:
            year = int(parts[0][0]) if parts[0][0] else None
            month = int(parts[0][1]) if len(parts[0]) >= 2 and parts[0][1] else None
            break

    return {
        "title": title,
        "journal": journal,
        "authors": ", ".join(authors_out),
        "year": year,
        "month": month,
    }


def extract_orcid_works() -> list[dict[str, Any]]:
    url = f"https://pub.orcid.org/v3.0/{ORCID_ID}/works"
    data = fetch_json(url, accept="application/json")
    if not data:
        print("Could not fetch ORCID works list; aborting cleanly.")
        return []

    discovered: list[dict[str, Any]] = []
    for group in data.get("group") or []:
        summaries = group.get("work-summary") or []
        if not summaries:
            continue
        summary = summaries[0]
        wtype = (summary.get("type") or "").lower()
        if wtype in SKIP_WORK_TYPES:
            continue

        title_obj = ((summary.get("title") or {}).get("title") or {})
        title = clean_text(title_obj.get("value"))
        if not title:
            continue

        # Skip journal cover/corrigendum/erratum entries from main article list
        if is_excluded_work(title, work_type=wtype):
            continue

        # Extract DOI
        doi = ""
        ext_ids = ((summary.get("external-ids") or {}).get("external-id") or [])
        for eid in ext_ids:
            if (eid.get("external-id-type") or "").lower() == "doi":
                doi = norm_doi(eid.get("external-id-value"))
                break
        if not doi or is_excluded_work(title, doi=doi, work_type=wtype):
            continue

        journal = clean_text(((summary.get("journal-title") or {}).get("value")))
        pub_date = summary.get("publication-date") or {}
        year_val = (pub_date.get("year") or {}).get("value")
        month_val = (pub_date.get("month") or {}).get("value")
        year = int(year_val) if year_val and str(year_val).isdigit() else None
        month = int(month_val) if month_val and str(month_val).isdigit() else None

        discovered.append({
            "doi": doi,
            "title": title,
            "journal": journal,
            "year": year,
            "month": month,
        })

    return discovered


def write_yaml_list(path: Path, header: str, items: list[dict[str, Any]]) -> None:
    dumped = yaml.safe_dump(
        items,
        sort_keys=False,
        allow_unicode=True,
        width=120,
        default_flow_style=False,
    )
    path.write_text(header + dumped, encoding="utf-8")


def main() -> int:
    pubs = load_yaml_list(PUBS_FILE)
    news = load_yaml_list(NEWS_FILE)
    covers = load_yaml_list(COVERS_FILE)
    chapters = load_yaml_list(CHAPTERS_FILE)

    known_pub_dois = extract_known_dois(pubs, covers, chapters)
    known_news_dois = extract_known_dois(news)

    orcid_works = extract_orcid_works()
    if not orcid_works:
        return 0

    new_pubs: list[dict[str, Any]] = []
    new_news: list[dict[str, Any]] = []

    for work in orcid_works:
        doi = work["doi"]
        if doi in known_pub_dois:
            continue

        # Enrich with Crossref for full author list & publication month
        cr = fetch_crossref_metadata(doi) or {}
        title = cr.get("title") or work["title"]
        journal = cr.get("journal") or work["journal"]
        year = cr.get("year") or work["year"]
        month = cr.get("month") or work["month"]
        authors = cr.get("authors") or ""

        if not year:
            continue

        # Double-check Crossref title/type isn't a cover or correction
        if is_excluded_work(title, doi=doi):
            continue

        date_label = format_date_label(year, month)
        entry: dict[str, Any] = {
            "title": title,
        }
        if authors:
            entry["authors"] = authors
        if journal:
            entry["journal"] = journal
        entry["year"] = year
        if month:
            entry["date_label"] = date_label
        entry["doi"] = doi
        entry["url"] = f"https://doi.org/{doi}"
        entry["badge"] = f"New · {year}"

        new_pubs.append(entry)
        known_pub_dois.add(doi)

        if doi not in known_news_dois:
            safe_title = html.escape(title)
            safe_journal = html.escape(journal) if journal else "peer-reviewed journal"
            new_news.append({
                "date": date_label,
                "tag": "Publication",
                "source": "orcid",
                "doi": doi,
                "text": f"New article published in <strong>{safe_journal}</strong>: <em>{safe_title}</em>.",
                "url": f"https://doi.org/{doi}",
                "link_label": "Read paper",
            })
            known_news_dois.add(doi)

    if not new_pubs:
        print("No new ORCID publications found. Data files are up to date.")
        return 0

    print(f"Found {len(new_pubs)} new publication(s) from ORCID.")
    updated_pubs = new_pubs + pubs
    updated_news = new_news + news

    write_yaml_list(
        PUBS_FILE,
        f"# Peer-reviewed publications (auto-synced weekly with ORCID {ORCID_ID})\n",
        updated_pubs,
    )
    write_yaml_list(
        NEWS_FILE,
        "# Recent Milestones & News (homepage shows latest 4 items + 'More on X' button)\n"
        "# Manual entries (`source: manual`) are preserved by scripts/sync_orcid.py\n",
        updated_news,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
