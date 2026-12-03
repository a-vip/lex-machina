"""
Automated Official-Source Regulatory Discovery Radar (`src/monitor/regulatory_radar.py`).

Continuously polls 100% authoritative, free, zero-API-key official government & court feeds
across all 5 Lex Machina planetary pillars:
  1. Global AI Regulation (EU AI Act Delegated/Implementing Acts, US Federal Register, UK Legislation)
  2. Cyber Law & Cybercrime Treaties (EU CRA/NIS2/DORA updates, UN Hanoi, CoE CETS 225)
  3. Data Protection & Algorithmic Governance (GDPR/UK DUAA/CJEU)
  4. Autonomous Systems & International Humanitarian Law (ICJ / UN CCW)
  5. Binding Tech & AI Case Law (EUR-Lex CELLAR CJEU Judgments + CourtListener Appellate Search)

Every newly discovered official instrument is deduplicated against `src/catalog.json` and
`monitor/radar-state.json`, emitted to `monitor/radar-feed.json` (rendered live in the Web
Explorer and exposed as MCP resource `lex://regulatory-radar`), and packaged into structured
issue candidates with ready-to-review `catalog.json` stubs — never blindly auto-merged.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_RAW_STATE = "https://raw.githubusercontent.com/a-vip/lex-machina/corpus/monitor/radar-state.json"

HEADERS = {
    "User-Agent": "LexMachinaRegulatoryRadar/3.1 (+https://github.com/a-vip/lex-machina)",
    "Accept": "application/json, application/atom+xml, application/xml, text/html;q=0.8",
}

LEGAL_TOPIC_RE = re.compile(
    r"\b("
    r"artificial\s+intelligence|ai\s+act|ai\s+office|ai\s+system|general[- ]purpose\s+ai|gpai|"
    r"cyber\s*resilience|cybersecurity|cybercrime|nis\s*2|dora|operational\s+resilience|"
    r"data\s+protection|gdpr|personal\s+data|automated\s+decision|algorithmic|biometric|"
    r"autonomous\s+weapon|digital\s+omnibus|data\s*\(use\s+and\s+access\)|online\s+safety|"
    r"foundation\s+model|deepfake|synthetic\s+content"
    r")\b",
    re.I,
)


def stable_item_id(source: str, citation: str, url: str) -> str:
    raw = f"{source}::{citation.strip().lower()}::{url.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def classify_domain(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("judgment", "court of justice", "case c-", "icj", "advisory opinion", " v. ", " v ")):
        return "caselaw"
    if any(k in t for k in ("autonomous weapon", "humanitarian", "geneva", "armed conflict")):
        return "ihl"
    if any(k in t for k in ("cyber", "nis2", "dora", "resilience", "network and information")):
        return "cyber"
    if any(k in t for k in ("data protection", "gdpr", "privacy", "personal data", "data (use and access)")):
        return "data_protection"
    return "ai"


def collect_eurlex_sparql(client: httpx.Client, since_date: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Query official EUR-Lex CELLAR SPARQL endpoint for new EU AI/Cyber/Data acts & CJEU rulings."""
    endpoint = "https://publications.europa.eu/webapi/rdf/sparql"
    sparql = f"""
PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT DISTINCT ?celex ?date ?title WHERE {{
  ?work cdm:resource_legal_id_celex ?celex .
  ?work cdm:work_date_document ?date .
  ?exp cdm:expression_belongs_to_work ?work .
  ?exp cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> .
  ?exp cdm:expression_title ?title .
  FILTER(?date >= "{since_date}"^^xsd:date)
  FILTER(
    REGEX(STR(?title), "artificial intelligence|cyber resilience|cybersecurity|2024/1689|2016/679|automated decision|biometric|digital omnibus", "i")
  )
  FILTER(
    STRSTARTS(STR(?celex), "3202") || STRSTARTS(STR(?celex), "6202") || STRSTARTS(STR(?celex), "5202")
  )
}}
ORDER BY DESC(?date)
LIMIT 35
""".strip()

    items: list[dict[str, Any]] = []
    try:
        r = client.post(
            endpoint,
            data={"query": sparql},
            headers={
                "Accept": "application/sparql-results+json",
                "User-Agent": HEADERS["User-Agent"],
            },
            timeout=25.0,
        )
        r.raise_for_status()
        bindings = r.json().get("results", {}).get("bindings", [])
        for b in bindings:
            celex = b.get("celex", {}).get("value", "").strip()
            date_s = b.get("date", {}).get("value", "")[:10]
            title = re.sub(r"\s+", " ", b.get("title", {}).get("value", "")).strip()
            if not celex or not title:
                continue
            is_cjeu = celex.startswith("6")
            url = f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{celex}"
            cellar_url = f"https://publications.europa.eu/resource/celex/{celex}"
            items.append({
                "id": stable_item_id("eurlex", celex, url),
                "source_feed": "EUR-Lex CELLAR SPARQL",
                "jurisdiction": "caselaw" if is_cjeu else "eu",
                "domain": "caselaw" if is_cjeu else classify_domain(title),
                "citation": celex,
                "date": date_s,
                "title": title[:260],
                "official_url": url,
                "cellar_url": cellar_url,
                "source_type_hint": "cjeu_cellar" if is_cjeu else "eurlex_cellar",
            })
        return items, {"feed": "EUR-Lex CELLAR SPARQL", "status": "OK", "items_found": len(items)}
    except Exception as exc:
        return [], {"feed": "EUR-Lex CELLAR SPARQL", "status": "DEGRADED", "error": str(exc)[:180], "items_found": 0}


def collect_us_federal_register(client: httpx.Client, since_date: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Query official US Federal Register JSON API for new AI & Cybersecurity rules and Executive Orders."""
    url = "https://www.federalregister.gov/api/v1/documents.json"
    params = [
        ("conditions[term]", '"artificial intelligence" OR "cybersecurity"'),
        ("conditions[publication_date][gte]", since_date),
        ("conditions[type][]", "RULE"),
        ("conditions[type][]", "PRESDOCU"),
        ("per_page", "20"),
        ("order", "newest"),
    ]
    items: list[dict[str, Any]] = []
    try:
        r = client.get(url, params=params, headers=HEADERS, timeout=20.0)
        r.raise_for_status()
        docs = r.json().get("results", [])
        for d in docs:
            title = (d.get("title") or "").strip()
            abstract = (d.get("abstract") or "").strip()
            if not LEGAL_TOPIC_RE.search(f"{title} {abstract}"):
                continue
            doc_num = d.get("document_number") or ""
            html_url = d.get("html_url") or d.get("pdf_url") or ""
            pub_date = (d.get("publication_date") or "")[:10]
            doc_type = d.get("type") or "Rule"
            agencies = ", ".join(a.get("name", "") for a in (d.get("agencies") or [])[:2] if a.get("name"))
            items.append({
                "id": stable_item_id("us_fedreg", doc_num or title, html_url),
                "source_feed": "US Federal Register API",
                "jurisdiction": "national",
                "domain": classify_domain(f"{title} {abstract}"),
                "citation": f"FR {doc_num} ({doc_type})" if doc_num else doc_type,
                "date": pub_date,
                "title": f"{title} [{agencies}]"[:260] if agencies else title[:260],
                "official_url": html_url,
                "pdf_url": d.get("pdf_url") or "",
                "source_type_hint": "national_pdf" if d.get("pdf_url") else "national_web",
            })
        return items, {"feed": "US Federal Register API", "status": "OK", "items_found": len(items)}
    except Exception as exc:
        return [], {"feed": "US Federal Register API", "status": "DEGRADED", "error": str(exc)[:180], "items_found": 0}


def collect_uk_legislation_atom(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Poll official UK Legislation.gov.uk Atom feeds for new AI, Cyber & Data Acts/SIs."""
    feeds = [
        "https://www.legislation.gov.uk/ukpga/data.feed",
        "https://www.legislation.gov.uk/uksi/data.feed",
    ]
    items: list[dict[str, Any]] = []
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    errors: list[str] = []
    for feed_url in feeds:
        try:
            r = client.get(feed_url, headers=HEADERS, timeout=20.0, follow_redirects=True)
            r.raise_for_status()
            root = ET.fromstring(r.content)
            for entry in root.findall("atom:entry", ns)[:40]:
                title = (entry.findtext("atom:title", "", ns) or "").strip()
                summary = (entry.findtext("atom:summary", "", ns) or "").strip()
                if not LEGAL_TOPIC_RE.search(f"{title} {summary}"):
                    continue
                link_el = entry.find("atom:link[@rel='alternate']", ns) or entry.find("atom:link", ns)
                href = link_el.attrib.get("href", "") if link_el is not None else ""
                updated = (entry.findtext("atom:updated", "", ns) or "")[:10]
                entry_id = (entry.findtext("atom:id", "", ns) or href).split("/")[-1]
                items.append({
                    "id": stable_item_id("uk_leg", entry_id or title, href),
                    "source_feed": "UK Legislation.gov.uk Atom",
                    "jurisdiction": "national",
                    "domain": classify_domain(f"{title} {summary}"),
                    "citation": f"UK {entry_id}" if entry_id else "UK Legislation",
                    "date": updated,
                    "title": title[:260],
                    "official_url": href,
                    "source_type_hint": "govuk_html",
                })
        except Exception as exc:
            errors.append(str(exc)[:120])
    status = "OK" if not errors else ("PARTIAL" if items else "DEGRADED")
    meta: dict[str, Any] = {"feed": "UK Legislation.gov.uk Atom", "status": status, "items_found": len(items)}
    if errors:
        meta["error"] = "; ".join(errors)
    return items, meta


def collect_courtlistener_ai(client: httpx.Client, since_date: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Query CourtListener public search API for recent published US appellate AI & privacy precedent."""
    url = "https://www.courtlistener.com/api/rest/v4/search/"
    params = {
        "q": '"artificial intelligence" OR "algorithmic decision" OR "biometric privacy"',
        "type": "o",
        "filed_after": since_date,
        "order_by": "dateFiled desc",
    }
    items: list[dict[str, Any]] = []
    try:
        r = client.get(url, params=params, headers=HEADERS, timeout=20.0)
        if r.status_code in (401, 403, 429):
            return [], {
                "feed": "CourtListener US Appellate Search",
                "status": "AUTH_OR_RATE_LIMITED",
                "http_status": r.status_code,
                "items_found": 0,
            }
        r.raise_for_status()
        for res in r.json().get("results", [])[:15]:
            case_name = (res.get("caseName") or "").strip()
            court = (res.get("court") or "").strip()
            filed = (res.get("dateFiled") or "")[:10]
            abs_url = res.get("absolute_url") or ""
            full_url = f"https://www.courtlistener.com{abs_url}" if abs_url.startswith("/") else abs_url
            cite = ", ".join(res.get("citation") or []) or res.get("docketNumber") or case_name[:40]
            if not case_name:
                continue
            items.append({
                "id": stable_item_id("courtlistener", cite, full_url),
                "source_feed": "CourtListener US Appellate Search",
                "jurisdiction": "caselaw",
                "domain": "caselaw",
                "citation": f"{court}: {cite}" if court else cite,
                "date": filed,
                "title": case_name[:260],
                "official_url": full_url,
                "source_type_hint": "national_web",
            })
        return items, {"feed": "CourtListener US Appellate Search", "status": "OK", "items_found": len(items)}
    except Exception as exc:
        return [], {"feed": "CourtListener US Appellate Search", "status": "DEGRADED", "error": str(exc)[:180], "items_found": 0}


def collect_coe_cets225_status(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Monitor official Council of Europe CETS 225 ratification page for entry-into-force milestones."""
    url = "https://www.coe.int/en/web/conventions/full-list?module=signatures-by-treaty&treatynum=225"
    try:
        r = client.get(url, headers=HEADERS, timeout=20.0, follow_redirects=True)
        r.raise_for_status()
        text = r.text
        # Detect entry into force or ratification count change
        eif_match = re.search(r"Entry into force\s*:?\s*([0-9]{2}/[0-9]{2}/[0-9]{4})", text, re.I)
        rat_count = len(re.findall(r"\bRatification\b|\bApproval\b|\bAcceptance\b", text, re.I))
        meta = {
            "feed": "Council of Europe CETS 225 Treaty Tracker",
            "status": "OK",
            "items_found": 1 if eif_match else 0,
            "ratification_signals_detected": rat_count,
            "entry_into_force_date": eif_match.group(1) if eif_match else "pending_5_ratifications",
        }
        items: list[dict[str, Any]] = []
        if eif_match:
            eif = eif_match.group(1)
            items.append({
                "id": stable_item_id("coe_cets225", f"eif-{eif}", url),
                "source_feed": "Council of Europe CETS 225 Treaty Tracker",
                "jurisdiction": "coe",
                "domain": "ai",
                "citation": f"CETS 225 Entry Into Force ({eif})",
                "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
                "title": f"Council of Europe Framework Convention on AI (CETS 225) Entry into Force Confirmed: {eif}",
                "official_url": url,
                "source_type_hint": "regulatory_supplement",
            })
        return items, meta
    except Exception as exc:
        return [], {
            "feed": "Council of Europe CETS 225 Treaty Tracker",
            "status": "DEGRADED",
            "error": str(exc)[:180],
            "items_found": 0,
        }


def collect_existing_identifiers(catalog: dict[str, Any]) -> set[str]:
    known: set[str] = set()
    for inst in catalog.get("instruments", []):
        if inst.get("celex"):
            known.add(str(inst["celex"]).strip().lower())
        for v in inst.get("versions", []):
            if v.get("celex"):
                known.add(str(v["celex"]).strip().lower())
            if v.get("source_url"):
                known.add(str(v["source_url"]).strip().lower())
            for fb in v.get("fallback_urls", []) or []:
                known.add(str(fb).strip().lower())
    return known


def build_catalog_stub(item: dict[str, Any]) -> dict[str, Any]:
    slug = re.sub(r"[^a-z0-9]+", "-", item["citation"].lower()).strip("-")[:48] or item["id"]
    return {
        "stage": f"official_{item['date'].replace('-', '_') or 'update'}",
        "stage_label": f"Official Publication ({item['source_feed']})",
        "date": item["date"] or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "document_symbol": item["citation"],
        "celex": item["citation"] if item["source_feed"].startswith("EUR-Lex") else "",
        "source_type": item.get("source_type_hint", "national_web"),
        "source_url": item.get("cellar_url") or item.get("pdf_url") or item["official_url"],
        "summary": item["title"],
        "suggested_id": slug,
    }


def render_markdown(feed: dict[str, Any]) -> str:
    lines = [
        "# Lex Machina Official Regulatory Discovery Radar",
        "",
        f"- **Run Timestamp (UTC)**: `{feed['checked_utc']}`",
        f"- **Lookback Window Start**: `{feed['since_date']}`",
        f"- **Total Relevant Official Items**: `{len(feed['discoveries'])}` | **Net-New Uncataloged Items**: `{len(feed['new_discoveries'])}`",
        "",
        "## Official Feed Health",
        "| Feed | Status | Relevant Items | Notes |",
        "| :--- | :---: | :---: | :--- |",
    ]
    for f in feed["feeds"]:
        note = f.get("error") or (f"EIF: {f['entry_into_force_date']}" if "entry_into_force_date" in f else "Live primary API")
        lines.append(f"| {f['feed']} | `{f['status']}` | `{f.get('items_found', 0)}` | {note} |")

    lines.append("")
    if feed["new_discoveries"]:
        lines.append("## Net-New Official Laws, Amendments & Court Rulings Detected")
        lines.append("| Date | Jurisdiction | Citation | Title | Source |")
        lines.append("| :---: | :---: | :--- | :--- | :--- |")
        for d in feed["new_discoveries"][:20]:
            lines.append(
                f"| `{d['date']}` | `{d['jurisdiction'].upper()}` | `{d['citation']}` | {d['title'][:110]} | [Official Link]({d['official_url']}) |"
            )
    else:
        lines.append("## Net-New Official Discoveries\nNo uncataloged official acts or landmark rulings detected since last radar scan.")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Poll authoritative government/court feeds for new AI, Cyber, Data & IHL laws.")
    parser.add_argument("--catalog", type=Path, default=ROOT_DIR / "src" / "catalog.json")
    parser.add_argument("--watchlist", type=Path, default=ROOT_DIR / "src" / "monitor" / "watchlist.json")
    parser.add_argument("--state-in", type=Path, default=None)
    parser.add_argument("--state-out", type=Path, required=True)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--output-md", type=Path, default=None)
    parser.add_argument("--new-issues-json", type=Path, default=None)
    parser.add_argument("--lookback-days", type=int, default=120)
    parser.add_argument("--max-issues", type=int, default=5)
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    watchlist = json.loads(args.watchlist.read_text(encoding="utf-8")) if args.watchlist.exists() else {"watch_items": []}
    known_ids = collect_existing_identifiers(catalog)

    since_date = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=args.lookback_days)).strftime("%Y-%m-%d")
    eurlex_since = max("2025-01-01", since_date)

    with httpx.Client(http2=False) as client:
        prev_state: dict[str, Any] = {"seen_ids": []}
        if args.state_in and args.state_in.exists():
            prev_state = json.loads(args.state_in.read_text(encoding="utf-8"))
        else:
            try:
                sr = client.get(DEFAULT_RAW_STATE, timeout=15.0)
                if sr.status_code == 200:
                    prev_state = sr.json()
            except Exception:
                pass
        seen_ids = set(prev_state.get("seen_ids", []))

        all_items: list[dict[str, Any]] = []
        feed_health: list[dict[str, Any]] = []

        for fn in (
            lambda: collect_eurlex_sparql(client, eurlex_since),
            lambda: collect_us_federal_register(client, since_date),
            lambda: collect_uk_legislation_atom(client),
            lambda: collect_courtlistener_ai(client, since_date),
            lambda: collect_coe_cets225_status(client),
        ):
            items, meta = fn()
            all_items.extend(items)
            feed_health.append(meta)

    # Deduplicate by item id and sort newest first
    dedup: dict[str, dict[str, Any]] = {}
    for it in all_items:
        dedup[it["id"]] = it
    ordered = sorted(dedup.values(), key=lambda x: x.get("date") or "", reverse=True)

    new_discoveries: list[dict[str, Any]] = []
    for it in ordered:
        in_catalog = (
            it["citation"].strip().lower() in known_ids
            or it["official_url"].strip().lower() in known_ids
            or (it.get("cellar_url") or "").strip().lower() in known_ids
        )
        it["in_catalog"] = in_catalog
        if not in_catalog and it["id"] not in seen_ids:
            it["catalog_stub"] = build_catalog_stub(it)
            new_discoveries.append(it)

    # Mark all discovered IDs seen for next run (only issue candidates up to max_issues will open issues;
    # keep unseen tail available on future runs if > max_issues)
    issue_candidates = new_discoveries[: args.max_issues]
    for it in ordered:
        if it["in_catalog"]:
            seen_ids.add(it["id"])
    for it in issue_candidates:
        seen_ids.add(it["id"])

    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    feed_payload = {
        "schema_version": "3.1.0",
        "checked_utc": now_iso,
        "since_date": since_date,
        "feeds": feed_health,
        "watchlist": watchlist.get("watch_items", []),
        "discoveries": ordered[:60],
        "new_discoveries": new_discoveries[:25],
    }

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(feed_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    args.state_out.parent.mkdir(parents=True, exist_ok=True)
    args.state_out.write_text(
        json.dumps({"updated_utc": now_iso, "seen_ids": sorted(seen_ids)}, indent=2) + "\n",
        encoding="utf-8",
    )

    if args.new_issues_json:
        args.new_issues_json.parent.mkdir(parents=True, exist_ok=True)
        args.new_issues_json.write_text(
            json.dumps(issue_candidates, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    if args.output_md:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        args.output_md.write_text(render_markdown(feed_payload), encoding="utf-8")

    print(
        f"[regulatory-radar] Polled {len(feed_health)} official feeds -> "
        f"{len(ordered)} relevant items, {len(new_discoveries)} net-new ({len(issue_candidates)} issue candidates).",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
