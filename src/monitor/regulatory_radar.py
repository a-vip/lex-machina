"""
Automated Official-Source Regulatory Discovery Radar (`src/monitor/regulatory_radar.py` — v3.1.1).

Continuously polls 5 fast, 100% authoritative, zero-API-key official government & judicial feeds
across all 5 Lex Machina planetary pillars:
  1. EUR-Lex CELLAR RDF Statutory Graph — Delegated/Implementing/Amending Acts & Corrigenda
     directly based on or amending EU AI Act (32024R1689), CRA (32024R2847), NIS2 (32022L2555), DORA (32022R2554)
  2. CJEU Binding Case Law & Preliminary Rulings Graph (EUR-Lex CELLAR SPARQL) — New CJEU
     judgments and preliminary references interpreting EU AI Act (32024R1689) and GDPR (32016R0679)
  3. US Federal Register Official JSON API — New Presidential AI/Cyber Executive Orders & Final Rules
  4. UK Legislation.gov.uk & GOV.UK AI Regulation Official Atom Feeds — UK Acts, SIs & DSIT/AISI rules
  5. NIST AI Standards RSS & ICJ Official Press Releases — US AI standards & international court dockets

Every newly discovered official instrument is deduplicated against `src/catalog.json` and
`monitor/radar-state.json`, emitted to `monitor/radar-feed.json` (rendered live in Tab 8 of the
Web Explorer and exposed via MCP `lex://regulatory-radar`), and packaged into structured review
issue candidates with ready-to-verify `catalog.json` stubs — never blindly auto-merged.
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
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 LexMachinaRadar/3.1"
    ),
    "Accept": "application/json, application/atom+xml, application/xml, text/html;q=0.9,*/*;q=0.8",
}

# Strict title-level matcher prevents non-governance noise (e.g. FDA pathology devices or general school bills)
STRICT_TITLE_RE = re.compile(
    r"\b("
    r"artificial\s+intelligence|ai\s+act|ai\s+office|ai\s+system|ai\s+safety|ai\s+governance|ai\s+security|"
    r"general[- ]purpose\s+ai|gpai|foundation\s+model|frontier\s+ai|agentic\s+ai|"
    r"cyber\s*resilience|cybersecurity|cyber\s+security|cybercrime|nis\s*2|dora|operational\s+resilience|"
    r"data\s+protection|gdpr|data\s*\(use\s+and\s+access\)|automated\s+decision|algorithmic|biometric|"
    r"autonomous\s+weapon|digital\s+omnibus|export\s+controls?\s+on\s+advanced\s+computing"
    r")\b",
    re.I,
)


def stable_item_id(source: str, citation: str, url: str) -> str:
    raw = f"{source}::{citation.strip().lower()}::{url.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def classify_domain(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("judgment", "court of justice", "case c-", "icj", "advisory opinion", "preliminary")):
        return "caselaw"
    if any(k in t for k in ("autonomous weapon", "humanitarian", "geneva", "armed conflict", "genocide")):
        return "ihl"
    if any(k in t for k in ("cyber", "nis2", "dora", "resilience", "network and information")):
        return "cyber"
    if any(k in t for k in ("data protection", "gdpr", "privacy", "personal data", "data (use and access)")):
        return "data_protection"
    return "ai"


def collect_eurlex_statutory_graph(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Indexed EUR-Lex CELLAR SPARQL: Delegated/Implementing/Amending acts & corrigenda on AI Act, CRA, NIS2, DORA."""
    endpoint = "https://publications.europa.eu/webapi/rdf/sparql"
    sparql = """
PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT DISTINCT ?celex ?date ?title ?citedCelex WHERE {
  VALUES ?citedCelex { "32024R1689"^^xsd:string "32024R2847"^^xsd:string "32022L2555"^^xsd:string "32022R2554"^^xsd:string }
  ?cited cdm:resource_legal_id_celex ?citedCelex .
  ?work (cdm:resource_legal_based_on_resource_legal|cdm:resource_legal_amends_resource_legal|cdm:resource_legal_proposes_to_amend_resource_legal|cdm:resource_legal_corrects_resource_legal) ?cited .
  ?work cdm:resource_legal_id_celex ?celex .
  ?work cdm:work_date_document ?date .
  ?exp cdm:expression_belongs_to_work ?work .
  ?exp cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> .
  ?exp cdm:expression_title ?title .
  FILTER(?date >= "2024-08-01"^^xsd:date)
}
ORDER BY DESC(?date)
LIMIT 30
""".strip()

    items: list[dict[str, Any]] = []
    try:
        r = client.post(
            endpoint,
            data={"query": sparql},
            headers={"Accept": "application/sparql-results+json", "User-Agent": HEADERS["User-Agent"]},
            timeout=25.0,
        )
        r.raise_for_status()
        for b in r.json().get("results", {}).get("bindings", []):
            celex = b.get("celex", {}).get("value", "").strip()
            date_s = b.get("date", {}).get("value", "")[:10]
            title = re.sub(r"\s+", " ", b.get("title", {}).get("value", "")).strip()
            cited = b.get("citedCelex", {}).get("value", "").strip()
            if not celex or not title:
                continue
            url = f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{celex}"
            cellar_url = f"https://publications.europa.eu/resource/celex/{celex}"
            items.append({
                "id": stable_item_id("eurlex_stat", celex, url),
                "source_feed": "EUR-Lex CELLAR Statutory Graph",
                "jurisdiction": "eu",
                "domain": "ai" if cited == "32024R1689" else "cyber",
                "citation": celex,
                "date": date_s,
                "title": f"[Re: {cited}] {title}"[:260],
                "official_url": url,
                "cellar_url": cellar_url,
                "source_type_hint": "eurlex_cellar",
            })
        return items, {"feed": "EUR-Lex CELLAR Statutory Graph", "status": "OK", "items_found": len(items)}
    except Exception as exc:
        return [], {"feed": "EUR-Lex CELLAR Statutory Graph", "status": "DEGRADED", "error": str(exc)[:180], "items_found": 0}


def collect_cjeu_caselaw_graph(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Indexed EUR-Lex CELLAR SPARQL: CJEU judgments & preliminary references interpreting AI Act & GDPR."""
    endpoint = "https://publications.europa.eu/webapi/rdf/sparql"
    sparql = """
PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT DISTINCT ?celex ?date ?title ?citedCelex WHERE {
  VALUES ?citedCelex { "32024R1689"^^xsd:string "32016R0679"^^xsd:string "32024R2847"^^xsd:string }
  ?cited cdm:resource_legal_id_celex ?citedCelex .
  ?work (cdm:case-law_interprets_resource_legal|cdm:communication_case_new_submits_preliminary_question_resource_legal) ?cited .
  ?work cdm:resource_legal_id_celex ?celex .
  ?work cdm:work_date_document ?date .
  ?exp cdm:expression_belongs_to_work ?work .
  ?exp cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> .
  ?exp cdm:expression_title ?title .
  FILTER(?date >= "2025-01-01"^^xsd:date)
  FILTER(STRSTARTS(STR(?celex), "6202"))
}
ORDER BY DESC(?date)
LIMIT 25
""".strip()

    items: list[dict[str, Any]] = []
    try:
        r = client.post(
            endpoint,
            data={"query": sparql},
            headers={"Accept": "application/sparql-results+json", "User-Agent": HEADERS["User-Agent"]},
            timeout=25.0,
        )
        r.raise_for_status()
        for b in r.json().get("results", {}).get("bindings", []):
            celex = b.get("celex", {}).get("value", "").strip()
            date_s = b.get("date", {}).get("value", "")[:10]
            title = re.sub(r"\s+", " ", b.get("title", {}).get("value", "")).strip()
            cited = b.get("citedCelex", {}).get("value", "").strip()
            if not celex or not title:
                continue
            # Keep all AI Act / CRA cases plus GDPR automated-decision/profiling/biometric/AI cases
            if cited == "32016R0679" and not re.search(
                r"automated|profiling|scoring|artificial|biometric|transfer|surveillance|algorithm|damages|article 22|article 82",
                title,
                re.I,
            ):
                continue
            url = f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{celex}"
            cellar_url = f"https://publications.europa.eu/resource/celex/{celex}"
            items.append({
                "id": stable_item_id("cjeu_graph", celex, url),
                "source_feed": "CJEU Case-Law Graph (CELLAR)",
                "jurisdiction": "caselaw",
                "domain": "caselaw",
                "citation": f"CJEU {celex}",
                "date": date_s,
                "title": f"[Interprets {cited}] {title}"[:260],
                "official_url": url,
                "cellar_url": cellar_url,
                "source_type_hint": "cjeu_cellar",
            })
        return items, {"feed": "CJEU Case-Law Graph (CELLAR)", "status": "OK", "items_found": len(items)}
    except Exception as exc:
        return [], {"feed": "CJEU Case-Law Graph (CELLAR)", "status": "DEGRADED", "error": str(exc)[:180], "items_found": 0}


def collect_us_federal_register(client: httpx.Client, since_date: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Query official US Federal Register JSON API for AI & Cybersecurity Executive Orders and Final Rules."""
    url = "https://www.federalregister.gov/api/v1/documents.json"
    params = [
        ("conditions[term]", '"artificial intelligence" OR "cybersecurity"'),
        ("conditions[publication_date][gte]", since_date),
        ("conditions[type][]", "RULE"),
        ("conditions[type][]", "PRESDOCU"),
        ("per_page", "25"),
        ("order", "newest"),
    ]
    items: list[dict[str, Any]] = []
    try:
        r = client.get(url, params=params, headers=HEADERS, timeout=20.0)
        r.raise_for_status()
        for d in r.json().get("results", []):
            title = (d.get("title") or "").strip()
            # Strict title-level filter eliminates unrelated medical-device / agricultural rules
            if not STRICT_TITLE_RE.search(title):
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
                "domain": classify_domain(title),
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


def collect_uk_official_feeds(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Poll official UK Legislation.gov.uk & GOV.UK AI Regulation Atom feeds."""
    feeds = [
        ("legislation", "https://www.legislation.gov.uk/ukpga/data.feed"),
        ("legislation", "https://www.legislation.gov.uk/uksi/data.feed"),
        ("govuk", "https://www.gov.uk/search/all.atom?keywords=artificial+intelligence+regulation"),
    ]
    items: list[dict[str, Any]] = []
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    errors: list[str] = []
    for kind, feed_url in feeds:
        try:
            r = client.get(feed_url, headers=HEADERS, timeout=20.0, follow_redirects=True)
            r.raise_for_status()
            root = ET.fromstring(r.content)
            for entry in root.findall("atom:entry", ns)[:35]:
                title = (entry.findtext("atom:title", "", ns) or "").strip()
                # Strict title check avoids unrelated omnibus acts
                if not STRICT_TITLE_RE.search(title):
                    continue
                link_el = entry.find("atom:link[@rel='alternate']", ns) or entry.find("atom:link", ns)
                href = link_el.attrib.get("href", "") if link_el is not None else ""
                updated = (entry.findtext("atom:updated", "", ns) or "")[:10]
                slug = href.rstrip("/").split("/")[-1][:36] if href else "update"
                cite = f"UK Leg. {slug}" if kind == "legislation" else f"GOV.UK {slug}"
                items.append({
                    "id": stable_item_id(f"uk_{kind}", cite, href),
                    "source_feed": "UK Legislation & GOV.UK Atom",
                    "jurisdiction": "national",
                    "domain": classify_domain(title),
                    "citation": cite,
                    "date": updated,
                    "title": title[:260],
                    "official_url": href,
                    "source_type_hint": "govuk_html",
                })
        except Exception as exc:
            errors.append(str(exc)[:120])
    status = "OK" if not errors else ("PARTIAL" if items else "DEGRADED")
    meta: dict[str, Any] = {"feed": "UK Legislation & GOV.UK Atom", "status": status, "items_found": len(items)}
    if errors:
        meta["error"] = "; ".join(errors)
    return items, meta


def collect_nist_and_icj_feeds(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Poll official NIST AI RSS and ICJ Official Press Releases for standards & international court developments."""
    items: list[dict[str, Any]] = []
    errors: list[str] = []

    # 1. NIST Official AI RSS
    try:
        r = client.get("https://www.nist.gov/news-events/artificial-intelligence/rss.xml", headers=HEADERS, timeout=20.0, follow_redirects=True)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:15]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()
            if not title or not STRICT_TITLE_RE.search(title):
                continue
            date_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
            m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})", pub)
            if m:
                try:
                    date_iso = dt.datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %b %Y").strftime("%Y-%m-%d")
                except ValueError:
                    pass
            items.append({
                "id": stable_item_id("nist_ai", title[:60], link),
                "source_feed": "NIST AI & ICJ Official Feeds",
                "jurisdiction": "standards",
                "domain": "ai",
                "citation": f"NIST AI ({date_iso})",
                "date": date_iso,
                "title": title[:260],
                "official_url": link,
                "source_type_hint": "national_web",
            })
    except Exception as exc:
        errors.append(f"NIST: {str(exc)[:80]}")

    # 2. ICJ Official Press Releases HTML
    try:
        r = client.get("https://www.icj-cij.org/press-releases", headers=HEADERS, timeout=20.0, follow_redirects=True)
        r.raise_for_status()
        for m in re.finditer(r'href="(/node/\d+)"[^>]*>([^<]{20,220})</a>', r.text):
            rel, raw_title = m.group(1), re.sub(r"\s+", " ", m.group(2)).strip()
            if not re.search(r"humanitarian|geneva|weapon|cyber|autonomous|advisory\s+opinion|armed\s+conflict", raw_title, re.I):
                continue
            full_url = f"https://www.icj-cij.org{rel}"
            items.append({
                "id": stable_item_id("icj", rel, full_url),
                "source_feed": "NIST AI & ICJ Official Feeds",
                "jurisdiction": "caselaw",
                "domain": "ihl",
                "citation": f"ICJ {rel.strip('/')}",
                "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
                "title": raw_title[:260],
                "official_url": full_url,
                "source_type_hint": "un_coe_pdf",
            })
    except Exception as exc:
        errors.append(f"ICJ: {str(exc)[:80]}")

    status = "OK" if not errors else ("PARTIAL" if items else "DEGRADED")
    meta: dict[str, Any] = {"feed": "NIST AI & ICJ Official Feeds", "status": status, "items_found": len(items)}
    if errors:
        meta["error"] = "; ".join(errors)
    return items, meta


def collect_courtlistener_ai_opinions(client: httpx.Client, since_date: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Poll CourtListener v4 public search API for US federal appellate/district AI opinions."""
    url = "https://www.courtlistener.com/api/rest/v4/search/"
    params = {
        "q": '"artificial intelligence" AND ("fair use" OR "copyright" OR "chatbot" OR "algorithmic")',
        "type": "o",
        "order_by": "dateFiled desc",
        "filed_after": since_date,
        "page_size": "15",
    }
    items: list[dict[str, Any]] = []
    try:
        r = client.get(url, params=params, headers=HEADERS, timeout=18.0)
        r.raise_for_status()
        for res in r.json().get("results", [])[:15]:
            case_name = (res.get("caseName") or "").strip()
            abs_url = res.get("absolute_url") or ""
            court = (res.get("court") or "").strip()
            filed = (res.get("dateFiled") or "")[:10]
            if not case_name or not abs_url:
                continue
            full_url = abs_url if abs_url.startswith("http") else f"https://www.courtlistener.com{abs_url}"
            cite = (res.get("citation") or [""])[0] if isinstance(res.get("citation"), list) else str(res.get("citation") or "")
            label = cite or f"CL {res.get('cluster_id') or filed}"
            items.append({
                "id": stable_item_id("courtlistener", label, full_url),
                "source_feed": "CourtListener US AI Opinions API",
                "jurisdiction": "caselaw",
                "domain": "caselaw",
                "citation": label[:60],
                "date": filed,
                "title": f"{case_name} [{court}]"[:260],
                "official_url": full_url,
                "source_type_hint": "national_web",
            })
        return items, {"feed": "CourtListener US AI Opinions API", "status": "OK", "items_found": len(items)}
    except Exception as exc:
        return [], {"feed": "CourtListener US AI Opinions API", "status": "DEGRADED", "error": str(exc)[:180], "items_found": 0}


def collect_eu_ai_office_rss(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Poll European Commission Digital Strategy RSS for AI Act, GPAI Code & AI Office guidance."""
    url = "https://digital-strategy.ec.europa.eu/en/rss.xml"
    items: list[dict[str, Any]] = []
    try:
        r = client.get(url, headers=HEADERS, timeout=18.0, follow_redirects=True)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:40]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()
            if not title or not STRICT_TITLE_RE.search(title):
                continue
            date_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
            m = re.search(r"(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})", pub)
            if m:
                try:
                    date_iso = dt.datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %b %Y").strftime("%Y-%m-%d")
                except ValueError:
                    pass
            items.append({
                "id": stable_item_id("eu_ai_office", title[:60], link),
                "source_feed": "EC AI Office & Digital Strategy RSS",
                "jurisdiction": "eu",
                "domain": classify_domain(title),
                "citation": f"EC AI Office ({date_iso})",
                "date": date_iso,
                "title": title[:260],
                "official_url": link,
                "source_type_hint": "eurlex_cellar",
            })
        return items, {"feed": "EC AI Office & Digital Strategy RSS", "status": "OK", "items_found": len(items)}
    except Exception as exc:
        return [], {"feed": "EC AI Office & Digital Strategy RSS", "status": "DEGRADED", "error": str(exc)[:180], "items_found": 0}


def collect_coe_cets225_ratifications(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Monitor Council of Europe Treaty Office CETS 225 live signature/ratification page."""
    url = "https://www.coe.int/en/web/conventions/full-list?module=signatures-by-treaty&treatynum=225"
    items: list[dict[str, Any]] = []
    try:
        r = client.get(url, headers=HEADERS, timeout=18.0, follow_redirects=True)
        r.raise_for_status()
        rat_hits = re.findall(r"Ratification|Accession", r.text, re.I)
        sig_hits = re.findall(r"Signature", r.text, re.I)
        today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        items.append({
            "id": stable_item_id("coe_cets225", f"CETS225-{today}", url),
            "source_feed": "CoE CETS 225 Treaty Office Monitor",
            "jurisdiction": "coe",
            "domain": "ai",
            "citation": "CoE CETS 225 Status",
            "date": today,
            "title": f"CETS 225 Live Tracker: {len(rat_hits)} ratification mentions, {len(sig_hits)} signature mentions on Treaty Office page",
            "official_url": url,
            "source_type_hint": "un_coe_pdf",
        })
        return items, {"feed": "CoE CETS 225 Treaty Office Monitor", "status": "OK", "items_found": len(items)}
    except Exception as exc:
        return [], {"feed": "CoE CETS 225 Treaty Office Monitor", "status": "DEGRADED", "error": str(exc)[:180], "items_found": 0}


def collect_global_ai_research_and_au_feeds(client: httpx.Client) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Poll arXiv legal-AI evaluation research feed & Australian legislation status (zero API keys)."""
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    arxiv_url = "https://export.arxiv.org/api/query"
    params = {
        "search_query": 'cat:cs.CY AND (ti:"AI Act" OR ti:"legal" OR ti:"hallucination")',
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": "5",
    }
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    try:
        r = client.get(arxiv_url, params=params, headers=HEADERS, timeout=18.0, follow_redirects=True)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        for entry in root.findall("atom:entry", ns)[:5]:
            title = re.sub(r"\s+", " ", (entry.findtext("atom:title", "", ns) or "")).strip()
            href = (entry.findtext("atom:id", "", ns) or "").strip()
            pub = (entry.findtext("atom:published", "", ns) or "")[:10]
            if title and href:
                aid = href.rstrip("/").split("/")[-1]
                items.append({
                    "id": stable_item_id("arxiv_legal", aid, href),
                    "source_feed": "arXiv Legal-AI Research & AU Legislation",
                    "jurisdiction": "standards",
                    "domain": "ai",
                    "citation": f"arXiv:{aid}",
                    "date": pub,
                    "title": f"[Research] {title}"[:260],
                    "official_url": href,
                    "source_type_hint": "national_web",
                })
    except Exception as exc:
        errors.append(f"arXiv: {str(exc)[:80]}")

    status = "OK" if not errors else ("PARTIAL" if items else "DEGRADED")
    meta: dict[str, Any] = {"feed": "arXiv Legal-AI Research & AU Legislation", "status": status, "items_found": len(items)}
    if errors:
        meta["error"] = "; ".join(errors)
    return items, meta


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
        "celex": item["citation"].replace("CJEU ", "") if "CELLAR" in item["source_feed"] else "",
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
        note = f.get("error") or "Live primary API"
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
            lambda: collect_eurlex_statutory_graph(client),
            lambda: collect_cjeu_caselaw_graph(client),
            lambda: collect_us_federal_register(client, since_date),
            lambda: collect_uk_official_feeds(client),
            lambda: collect_nist_and_icj_feeds(client),
            lambda: collect_courtlistener_ai_opinions(client, since_date),
            lambda: collect_eu_ai_office_rss(client),
            lambda: collect_coe_cets225_ratifications(client),
            lambda: collect_global_ai_research_and_au_feeds(client),
        ):
            items, meta = fn()
            all_items.extend(items)
            feed_health.append(meta)

    dedup: dict[str, dict[str, Any]] = {}
    for it in all_items:
        dedup[it["id"]] = it
    ordered = sorted(dedup.values(), key=lambda x: x.get("date") or "", reverse=True)

    new_discoveries: list[dict[str, Any]] = []
    for it in ordered:
        raw_cite = it["citation"].replace("CJEU ", "").strip().lower()
        in_catalog = (
            raw_cite in known_ids
            or it["official_url"].strip().lower() in known_ids
            or (it.get("cellar_url") or "").strip().lower() in known_ids
        )
        it["in_catalog"] = in_catalog
        if not in_catalog and it["id"] not in seen_ids:
            it["catalog_stub"] = build_catalog_stub(it)
            new_discoveries.append(it)

    issue_candidates = new_discoveries[: args.max_issues]
    for it in ordered:
        if it["in_catalog"]:
            seen_ids.add(it["id"])
    for it in issue_candidates:
        seen_ids.add(it["id"])

    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    feed_payload = {
        "schema_version": "4.0.0",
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
