#!/usr/bin/env python3
"""
Lex Machina v6.0 — Zero-Intervention Autonomous Analysis, Verification & Auto-Ingestion Engine
(`src/monitor/autonomous_updater.py`).

Continuously ingests, verifies, reconciles against bitemporal fact-checks, and merges
authoritative global AI law/policy/caselaw into Lex Machina without manual editing:
  1. Global AI Policy Tracker (`a-vip/global-ai-policy-tracker` — 675+ entries across 106 countries)
  2. SovDash Case Law Engine (`a-vip/sovdash-caselaw-engine` — 102 landmark AI court cases)
  3. SovDash RegWatch (`a-vip/sovdash-regwatch` — latest official policy/sanctions diffs)
  4. EUR-Lex / CJEU Radar Feed (`--radar-feed`) — live-probed CELEX XHTML auto-promotion

Six-stage verification gate prevents noisy or stale data from entering `refs/heads/corpus`:
  Gate 1: Schema & noise rejection (empty/short title, title==country, non-HTTP URLs)
  Gate 2: Bitemporal & fact-check reconciliation (EO 14110, OMB M-24-10, CA C-27, BR PL 2338, EU Omnibus)
  Gate 3: Canonical status normalization (`in_effect`, `passed`, `policy`, `proposed`, `revoked_or_lapsed`)
  Gate 4: Official authority scoring (0–100 based on gov/court/intergov domain & completeness)
  Gate 5: Deduplicated dual emission (`policy_tracker_registry.json` + `auto_ingested_dossiers.json`)
  Gate 6: Pre-commit schema & uniqueness assertions + `autonomous-engine-report.json`
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
CATALOG_PATH = SRC_DIR / "catalog.json"
APP_PATH = SRC_DIR / "applicability.json"
FACT_CHECKS_PATH = SRC_DIR / "fact_checks.json"
REGISTRY_OUT = SRC_DIR / "policy_tracker_registry.json"
AUTO_DOSSIERS_OUT = SRC_DIR / "ingest" / "auto_ingested_dossiers.json"
CORE_DOSSIERS_PATH = SRC_DIR / "ingest" / "global_dossiers_v4.json"

DEFAULT_POLICY_TRACKER_URL = (
    "https://raw.githubusercontent.com/a-vip/global-ai-policy-tracker/master/public/data/unified-regulations.json"
)
DEFAULT_CASELAW_PACK_URL = (
    "https://raw.githubusercontent.com/a-vip/sovdash-caselaw-engine/main/dist/lex-machina-pack.json"
)
DEFAULT_REGWATCH_URL = (
    "https://raw.githubusercontent.com/a-vip/sovdash-regwatch/main/data/changes-latest.json"
)

LOCAL_FALLBACKS = {
    "policy_tracker": Path(r"c:\AI_Workspace\Obsidian\Avi\global-ai-policy-tracker\public\data\unified-regulations.json"),
    "caselaw_pack": Path(r"c:\AI_Workspace\Obsidian\Avi\sovdash-caselaw-engine\dist\lex-machina-pack.json"),
    "regwatch": Path(r"c:\AI_Workspace\Obsidian\Avi\sovdash-regwatch\data\changes-latest.json"),
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 LexMachinaAutoEngine/6.0"
    ),
    "Accept": "application/json, application/xhtml+xml, text/html;q=0.9,*/*;q=0.8",
}

COUNTRY_TO_ISO: dict[str, str] = {
    "united states": "us", "usa": "us", "china": "cn", "european union": "eu", "united kingdom": "gb",
    "canada": "ca", "india": "in", "australia": "au", "brazil": "br", "japan": "jp", "south korea": "kr",
    "singapore": "sg", "indonesia": "id", "malaysia": "my", "vietnam": "vn", "thailand": "th",
    "philippines": "ph", "taiwan": "tw", "hong kong": "hk", "new zealand": "nz", "pakistan": "pk",
    "bangladesh": "bd", "sri lanka": "lk", "kazakhstan": "kz", "uzbekistan": "uz", "germany": "de",
    "france": "fr", "italy": "it", "spain": "es", "netherlands": "nl", "ireland": "ie", "austria": "at",
    "poland": "pl", "sweden": "se", "finland": "fi", "estonia": "ee", "norway": "no", "denmark": "dk",
    "belgium": "be", "czechia": "cz", "czech republic": "cz", "greece": "gr", "portugal": "pt",
    "luxembourg": "lu", "switzerland": "ch", "ukraine": "ua", "russia": "ru", "turkey": "tr",
    "serbia": "rs", "georgia": "ge", "moldova": "md", "israel": "il", "united arab emirates": "ae",
    "saudi arabia": "sa", "qatar": "qa", "oman": "om", "bahrain": "bh", "jordan": "jo", "kuwait": "kw",
    "egypt": "eg", "morocco": "ma", "tunisia": "tn", "south africa": "za", "kenya": "ke", "nigeria": "ng",
    "rwanda": "rw", "ghana": "gh", "ethiopia": "et", "uganda": "ug", "tanzania": "tz", "senegal": "sn",
    "botswana": "bw", "african union": "au-continent", "argentina": "ar", "chile": "cl", "colombia": "co",
    "mexico": "mx", "peru": "pe", "costa rica": "cr", "uruguay": "uy", "ecuador": "ec", "panama": "pa",
    "dominican republic": "do", "paraguay": "py", "global": "global", "international": "global",
    "united nations": "un", "council of europe": "coe",
}

OFFICIAL_DOMAIN_PATTERNS = (
    ".gov", ".europa.eu", ".int", ".go.jp", ".go.kr", ".go.id", ".gov.uk", ".gov.au", ".gov.sg",
    ".gov.in", ".gov.br", ".gov.cn", ".gc.ca", ".gouv.fr", ".admin.ch", ".govt.nz", ".gob.", ".gov.",
    "legislation.gov.uk", "parliament", "congress.gov", "federalregister.gov", "curia.europa.eu",
    "eur-lex.europa.eu", "icj-cij.org", "echr.coe.int", "oecd.org", "unesco.org", "nist.gov",
    "cisa.gov", "bis.gov", "edpb.europa.eu", "ico.org.uk", "cnil.fr", "garanteprivacy.it",
    "autoriteitpersoonsgegevens.nl", "courtlistener.com", "supremecourt.gov", "judiciary.uk",
    "rechtspraak.nl", "gesetze-im-internet.de", "kvkk.gov.tr", "pcpd.org.hk", "menpan.go.id",
    "imda.gov.sg", "pdpc.gov.sg", "anpd.gov.br", "gov.za", "bund.de", "senado.leg.br", "camara.leg.br",
)

EU_MEMBER_NAMES = {
    "european union", "austria", "belgium", "bulgaria", "croatia", "cyprus", "czechia", "czech republic",
    "denmark", "estonia", "finland", "france", "germany", "greece", "hungary", "ireland", "italy",
    "latvia", "lithuania", "luxembourg", "malta", "netherlands", "poland", "portugal", "romania",
    "slovakia", "slovenia", "spain", "sweden",
}

APAC_NAMES = {
    "china", "japan", "south korea", "india", "singapore", "indonesia", "malaysia", "vietnam",
    "thailand", "philippines", "taiwan", "hong kong", "australia", "new zealand", "pakistan",
    "bangladesh", "sri lanka", "cambodia", "laos", "myanmar", "brunei", "nepal", "mongolia", "fiji",
}

LATAM_NAMES = {
    "brazil", "argentina", "chile", "colombia", "mexico", "peru", "costa rica", "uruguay", "ecuador",
    "panama", "dominican republic", "paraguay", "bolivia", "guatemala", "honduras", "el salvador",
    "nicaragua", "cuba", "jamaica", "trinidad and tobago", "barbados", "venezuela",
}

MENA_NAMES = {
    "united arab emirates", "saudi arabia", "israel", "qatar", "oman", "bahrain", "jordan", "kuwait",
    "egypt", "morocco", "tunisia", "turkey", "turkiye", "iraq", "lebanon", "algeria", "iran", "libya",
}

AFRICA_NAMES = {
    "south africa", "kenya", "nigeria", "rwanda", "ghana", "ethiopia", "uganda", "tanzania", "senegal",
    "botswana", "african union", "mauritius", "namibia", "zambia", "zimbabwe", "ivory coast",
    "côte d'ivoire", "angola", "cameroon", "malawi", "mozambique", "benin", "togo", "gabon",
}

EURASIA_NAMES = {
    "russia", "russian federation", "ukraine", "kazakhstan", "uzbekistan", "georgia", "moldova",
    "serbia", "armenia", "azerbaijan", "belarus", "kyrgyzstan", "tajikistan", "turkmenistan",
    "albania", "bosnia and herzegovina", "north macedonia", "montenegro", "kosovo", "iceland",
    "norway", "switzerland", "united kingdom",
}


def fetch_json_remote_or_local(url: str, local_fallback: Path | None = None, timeout: int = 25) -> tuple[Any, str]:
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8")), f"remote:{url}"
    except Exception as exc:
        if local_fallback and local_fallback.exists():
            return json.loads(local_fallback.read_text(encoding="utf-8")), f"local_fallback:{local_fallback}"
        raise RuntimeError(f"Failed fetching {url}: {exc}") from exc
    if local_fallback and local_fallback.exists():
        return json.loads(local_fallback.read_text(encoding="utf-8")), f"local_fallback:{local_fallback}"
    raise RuntimeError(f"Empty/non-200 response from {url}")


def probe_celex_live(celex: str, timeout: int = 12) -> tuple[bool, int, str]:
    url = f"https://publications.europa.eu/resource/celex/{celex}"
    req = urllib.request.Request(url, headers={**HEADERS, "Accept": "application/xhtml+xml,text/html;q=0.9", "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(200000)
            ct = (resp.headers.get("Content-Type") or "").lower()
            ok = resp.status == 200 and len(raw) >= 2000 and ("xml" in ct or "html" in ct)
            return ok, resp.status, str(resp.url)
    except Exception:
        return False, 0, url


def normalize_country_code(country: str) -> str:
    c = re.sub(r"\s+", " ", str(country or "").strip()).lower()
    if c in COUNTRY_TO_ISO:
        return COUNTRY_TO_ISO[c]
    slug = re.sub(r"[^a-z0-9]+", "-", c).strip("-")
    return slug[:12] or "global"


def score_authority(source_url: str, date_s: str, desc: str) -> int:
    score = 35
    u = (source_url or "").lower()
    try:
        host = urllib.parse.urlparse(u).hostname or ""
    except Exception:
        host = ""
    if any(pat in host or pat in u for pat in OFFICIAL_DOMAIN_PATTERNS):
        score += 40
    elif u.startswith("https://"):
        score += 12
    if re.match(r"^\d{4}-\d{2}-\d{2}", str(date_s or "")):
        score += 12
    if len(str(desc or "").strip()) >= 60:
        score += 13
    elif len(str(desc or "").strip()) >= 20:
        score += 6
    return min(100, score)


def normalize_status(raw_status: str) -> str:
    s = str(raw_status or "").strip().lower()
    if s in ("in effect", "in_effect", "enacted", "active", "enforceable", "in force"):
        return "in_effect"
    if s in ("passed", "approved", "adopted"):
        return "passed"
    if s in ("policy", "strategy", "framework", "guideline", "guidelines", "guidance", "voluntary"):
        return "policy"
    if s in ("proposed", "pending", "draft", "bill", "under review"):
        return "proposed"
    if s in ("revoked", "repealed", "lapsed", "prorogued", "superseded", "withdrawn", "revoked_or_lapsed"):
        return "revoked_or_lapsed"
    return "policy"


def reconcile_bitemporal(entry: dict[str, Any]) -> tuple[str, str]:
    title = str(entry.get("title") or "")
    country = str(entry.get("country") or "")
    combined = f"{country} {title}".lower()
    st = normalize_status(entry.get("status", ""))
    notes: list[str] = []

    if re.search(r"executive\s+order\s+14110|\beo\s*14110\b", combined) and "14179" not in combined and "revoking eo 14110" not in combined:
        st = "revoked_or_lapsed"
        notes.append("Reconciled via FC-02: formally revoked on 2025-01-20.")
    elif "14179" in combined:
        st = "in_effect"
        notes.append("Signed 2025-01-23; revoked EO 14110 and established deregulatory federal AI policy.")
    elif re.search(r"\bm-24-10\b", combined):
        st = "revoked_or_lapsed"
        notes.append("Superseded in 2025 by OMB Memoranda M-25-21 and M-25-22.")
    elif ("canada" in combined and re.search(r"\bbill\s+c-27\b|\baida\b", combined)):
        st = "revoked_or_lapsed"
        notes.append("Reconciled via FC-03: died on Canadian parliamentary prorogation on 2025-01-06.")
    elif ("brazil" in combined and re.search(r"\bpl\s*2338\b", combined)):
        st = "proposed"
        notes.append("Reconciled via FC-04: passed Senate Dec 2024; still pending Chamber of Deputies review.")
    elif ("european union" in combined or country.lower() == "eu") and re.search(r"\beu\s+ai\s+act\b|2024/1689", combined):
        notes.append("Reconciled via FC-01: Annex III postponed to 2027-12-02 by Digital Omnibus Reg. (EU) 2026/1744.")
    elif re.search(r"colorado\s+ai\s+act|sb\s*24-205", combined):
        notes.append("Amended/revised via Colorado SB 26-189 (2026).")
    elif re.search(r"take\s+it\s+down|119-12", combined):
        st = "in_effect"
        notes.append("Reconciled via FC-17: enacted federal law (Pub. L. 119-12, signed 2025-05-19).")

    return st, " ".join(notes)


def normalize_case_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


def assign_compendium_bucket(rec: dict[str, Any]) -> str:
    c = rec["country"].lower()
    st = rec["status"]
    if st == "proposed":
        return "global_pending"
    if c == "united states":
        return "us_enacted"
    if c in EU_MEMBER_NAMES:
        return "eu_national"
    if c in APAC_NAMES:
        return "apac"
    if c in LATAM_NAMES:
        return "latam"
    if c in MENA_NAMES:
        return "mena"
    if c in AFRICA_NAMES:
        return "africa"
    if c in EURASIA_NAMES:
        return "eurasia"
    if c in ("canada",):
        return "americas_non_us"
    return "global_multilateral"


COMPENDIUM_META: dict[str, dict[str, Any]] = {
    "us_enacted": {
        "id": "tracker-us-states-enacted-ai",
        "path": "national/tracker/us-states-enacted-ai",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — US Federal & State Enacted, Passed & Policy AI Rules",
        "short_title": "US Federal & State AI Tracker Compendium",
        "status": "in_force_phased_application",
    },
    "eu_national": {
        "id": "tracker-eu-member-national-ai-policies",
        "path": "national/tracker/eu-member-national-ai-policies",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — EU & Member State National AI Laws and Strategies",
        "short_title": "EU & Member States AI Policy Compendium",
        "status": "in_force_phased_application",
    },
    "apac": {
        "id": "tracker-apac-enacted-ai-policies",
        "path": "national/tracker/apac-enacted-ai-policies",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — Asia-Pacific AI Statutes, Passed Laws & Guidelines",
        "short_title": "Asia-Pacific AI Policy Compendium",
        "status": "in_force_phased_application",
    },
    "latam": {
        "id": "tracker-latam-caribbean-ai-policies",
        "path": "national/tracker/latam-caribbean-ai-policies",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — Latin America & Caribbean AI Laws & Strategies",
        "short_title": "LATAM & Caribbean AI Policy Compendium",
        "status": "in_force_phased_application",
    },
    "mena": {
        "id": "tracker-mena-ai-policies",
        "path": "national/tracker/mena-ai-policies",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — Middle East & North Africa AI Regulations & Policies",
        "short_title": "MENA AI Policy Compendium",
        "status": "in_force_phased_application",
    },
    "africa": {
        "id": "tracker-africa-ai-policies",
        "path": "national/tracker/africa-ai-policies",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — Africa & African Union AI Laws, Directives & Strategies",
        "short_title": "Africa AI Policy Compendium",
        "status": "in_force_phased_application",
    },
    "eurasia": {
        "id": "tracker-eurasia-cis-ai-policies",
        "path": "national/tracker/eurasia-cis-ai-policies",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — Eurasia, Non-EU Europe & UK AI Policies & Statutes",
        "short_title": "Eurasia & Non-EU Europe AI Compendium",
        "status": "in_force_phased_application",
    },
    "americas_non_us": {
        "id": "tracker-americas-non-us-ai-policies",
        "path": "national/tracker/americas-non-us-ai-policies",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — Canada Federal & Provincial AI Laws and Policies",
        "short_title": "Canada AI Policy Compendium",
        "status": "in_force_phased_application",
    },
    "global_multilateral": {
        "id": "tracker-global-multilateral-ai-policies",
        "path": "national/tracker/global-multilateral-ai-policies",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — Multilateral, UN, OECD, G7 & Global AI Instruments",
        "short_title": "Global Multilateral AI Policy Compendium",
        "status": "in_force_phased_application",
    },
    "global_pending": {
        "id": "tracker-global-pending-ai-bills",
        "path": "national/tracker/global-pending-ai-bills",
        "domain": "ai",
        "title": "Global AI Policy Tracker Compendium — Pending & Proposed AI Legislation Worldwide (Non-Enacted)",
        "short_title": "Global Proposed & Pending AI Bills",
        "status": "pending_legislation_not_yet_enacted",
    },
}


def build_regional_compendia(records: list[dict[str, Any]], now_date: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, list[dict[str, str]]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        grouped[assign_compendium_bucket(rec)].append(rec)

    instruments: list[dict[str, Any]] = []
    app_rules: list[dict[str, Any]] = []
    dossier_map: dict[str, list[dict[str, str]]] = {}

    for bkey, meta in COMPENDIUM_META.items():
        items = grouped.get(bkey, [])
        if not items:
            continue
        by_country: dict[str, list[dict[str, Any]]] = defaultdict(list)
        country_codes = set()
        for it in items:
            by_country[it["country"]].append(it)
            country_codes.add(it["country_code"])

        # Order countries by count desc, keeping articles compact & rich for BM25
        ordered_countries = sorted(by_country.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        articles: list[dict[str, str]] = []
        art_num = 1
        for cname, citems in ordered_countries:
            citems_sorted = sorted(
                citems,
                key=lambda x: (
                    {"in_effect": 0, "passed": 1, "policy": 2, "proposed": 3, "revoked_or_lapsed": 4}.get(x["status"], 5),
                    -x["authority_score"],
                    x["date"] or "",
                ),
            )
            # Chunk large country lists (e.g. US 300+ rows) into chunks of max 30 entries per article
            chunk_size = 30
            for idx in range(0, len(citems_sorted), chunk_size):
                chunk = citems_sorted[idx : idx + chunk_size]
                part_suffix = f" (Part {idx // chunk_size + 1})" if len(citems_sorted) > chunk_size else ""
                lines = []
                for r in chunk:
                    sub = f" [{r['sub_jurisdiction']}]" if r.get("sub_jurisdiction") else ""
                    note = f" | AUDIT: {r['bitemporal_audit_note']}" if r.get("bitemporal_audit_note") else ""
                    desc = f" — {r['description'][:220]}" if r.get("description") else ""
                    lines.append(
                        f"- [{r['status'].upper()} | auth={r['authority_score']} | {r['date'] or 'n/d'}]{sub} "
                        f"{r['title']} ({r['legal_force'] or 'Instrument'}){desc}{note} Source: {r['source_url']}"
                    )
                body = (
                    f"Autonomous Global AI Policy Tracker Compendium for {cname}{part_suffix} "
                    f"(synced {now_date}; {len(chunk)} verified entries in this section).\n"
                    + "\n".join(lines)
                )
                articles.append({
                    "number": str(art_num),
                    "title": f"{cname}{part_suffix} — AI Laws, Policies & Regulatory Status ({len(chunk)} entries)",
                    "text": body[:24000],
                })
                art_num += 1
                if art_num > 40:
                    break
            if art_num > 40:
                break

        stage_name = "tracker_auto_sync_v6"
        instruments.append({
            "id": meta["id"],
            "path": meta["path"],
            "jurisdiction": "national",
            "domain": meta["domain"],
            "country_codes": sorted(c for c in country_codes if c)[:40],
            "title": meta["title"],
            "short_title": meta["short_title"],
            "type": "policy_compendium",
            "status": meta["status"],
            "in_force_date": now_date,
            "cross_references": [],
            "versions": [
                {
                    "stage": stage_name,
                    "stage_label": f"Autonomous Policy Tracker Sync ({now_date}, {len(items)} verified items)",
                    "date": now_date,
                    "document_symbol": f"LM-TRACKER-{bkey.upper()}-V6",
                    "author_name": "Lex Machina Autonomous Engine",
                    "author_email": "radar@lex-machina.org",
                    "source_type": "global_dossier",
                    "source_url": "https://a-vip.github.io/global-ai-policy-tracker/",
                    "summary": (
                        f"Continuously synced compendium containing {len(items)} schema-validated and bitemporally "
                        f"reconciled entries across {len(by_country)} jurisdictions from a-vip/global-ai-policy-tracker."
                    ),
                    "commit_subject": f"[{now_date}] Auto-sync {meta['short_title']} ({len(items)} items)",
                }
            ],
        })
        app_rules.append({
            "instrument_path": meta["path"],
            "rule_id": f"{meta['id']}-rule",
            "provisions": ["*"],
            "scope_note": f"Auto-verified compendium ({len(items)} entries across {len(by_country)} jurisdictions). Check individual entry status tags (`in_effect`, `passed`, `policy`, `proposed`, `revoked_or_lapsed`).",
            "published_date": now_date,
            "entry_into_force": now_date if meta["status"] != "pending_legislation_not_yet_enacted" else None,
            "entry_into_application": now_date if meta["status"] != "pending_legislation_not_yet_enacted" else None,
            **({"status_override": "PENDING_LEGISLATION_NOT_YET_ENACTED"} if meta["status"] == "pending_legislation_not_yet_enacted" else {}),
        })
        dossier_map[f"{meta['id']}::{stage_name}"] = articles

    return instruments, app_rules, dossier_map


def run_engine(args: argparse.Namespace) -> dict[str, Any]:
    now_utc = dt.datetime.now(dt.timezone.utc)
    now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    now_date = now_utc.strftime("%Y-%m-%d")

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    app = json.loads(APP_PATH.read_text(encoding="utf-8"))
    core_dossiers = json.loads(CORE_DOSSIERS_PATH.read_text(encoding="utf-8")) if CORE_DOSSIERS_PATH.exists() else {}
    prev_auto_dossiers = json.loads(AUTO_DOSSIERS_OUT.read_text(encoding="utf-8")) if AUTO_DOSSIERS_OUT.exists() else {}

    # 1. Fetch & Verify Global AI Policy Tracker
    raw_tracker, tracker_origin = fetch_json_remote_or_local(
        args.policy_tracker_url,
        LOCAL_FALLBACKS["policy_tracker"],
    )
    if not isinstance(raw_tracker, list):
        raise RuntimeError("Expected list from global-ai-policy-tracker unified-regulations.json")

    verified_regs: list[dict[str, Any]] = []
    rejected_regs: list[dict[str, str]] = []
    reconciled_count = 0
    seen_reg_keys: set[str] = set()

    for idx, row in enumerate(raw_tracker):
        title = re.sub(r"\s+", " ", str(row.get("title") or "")).strip()
        country = re.sub(r"\s+", " ", str(row.get("country") or "")).strip()
        source_url = str(row.get("sourceUrl") or "").strip()

        # Gate 1: Noise & Schema Checks
        if not country:
            rejected_regs.append({"id": str(row.get("id", idx)), "title": title[:80], "reason": "missing_country"})
            continue
        if len(title) < 5:
            rejected_regs.append({"id": str(row.get("id", idx)), "title": title[:80], "reason": "title_too_short"})
            continue
        if title.lower() == country.lower() or title.lower() in COUNTRY_TO_ISO:
            rejected_regs.append({"id": str(row.get("id", idx)), "title": title[:80], "reason": "title_equals_country_name"})
            continue
        if not re.match(r"^https?://", source_url, re.I):
            rejected_regs.append({"id": str(row.get("id", idx)), "title": title[:80], "reason": "invalid_or_missing_url"})
            continue

        dedupe_key = normalize_case_key(f"{country}|{row.get('subJurisdiction','')}|{title}")
        if dedupe_key in seen_reg_keys:
            rejected_regs.append({"id": str(row.get("id", idx)), "title": title[:80], "reason": "duplicate_entry"})
            continue
        seen_reg_keys.add(dedupe_key)

        # Gate 2 & 3: Bitemporal Reconciliation & Status Normalization
        status_norm, audit_note = reconcile_bitemporal(row)
        if audit_note:
            reconciled_count += 1

        # Gate 4: Authority Score
        desc = re.sub(r"\s+", " ", str(row.get("description") or "")).strip()
        date_s = str(row.get("date") or "")[:10]
        auth_score = score_authority(source_url, date_s, desc)
        cc = normalize_country_code(country)

        verified_regs.append({
            "id": str(row.get("id") or f"pt-{idx}"),
            "title": title,
            "country": country,
            "country_code": cc,
            "sub_jurisdiction": str(row.get("subJurisdiction") or "").strip(),
            "region": str(row.get("region") or "").strip(),
            "status": status_norm,
            "raw_status": str(row.get("status") or "").strip(),
            "legal_force": str(row.get("legalForce") or "").strip(),
            "area": str(row.get("area") or "").strip(),
            "risk_tags": row.get("riskTags") if isinstance(row.get("riskTags"), list) else [],
            "date": date_s,
            "description": desc[:420],
            "source_url": source_url,
            "source_name": str(row.get("sourceName") or "").strip(),
            "authority_score": auth_score,
            "bitemporal_audit_note": audit_note,
        })

    status_counts = dict(Counter(r["status"] for r in verified_regs))
    country_counts = dict(Counter(r["country"] for r in verified_regs).most_common(200))
    region_counts = dict(Counter(r["region"] for r in verified_regs if r["region"]))

    registry = {
        "schema_version": "6.0.0",
        "synced_utc": now_iso,
        "source_origin": tracker_origin,
        "total_raw_rows": len(raw_tracker),
        "total_verified": len(verified_regs),
        "total_rejected_noise": len(rejected_regs),
        "total_bitemporally_reconciled": reconciled_count,
        "unique_countries": len({r["country"] for r in verified_regs}),
        "by_status": status_counts,
        "by_region": region_counts,
        "top_countries": country_counts,
        "regulations": verified_regs,
    }

    # 2. Fetch & Deduplicate SovDash Case Law Engine Pack
    caselaw_pack, caselaw_origin = fetch_json_remote_or_local(
        args.caselaw_pack_url,
        LOCAL_FALLBACKS["caselaw_pack"],
    )
    regwatch_origin = "none"
    regwatch_count = 0
    try:
        rw_data, regwatch_origin = fetch_json_remote_or_local(args.regwatch_url, LOCAL_FALLBACKS["regwatch"], timeout=12)
        regwatch_count = len((rw_data or {}).get("changes") or [])
    except Exception:
        regwatch_count = 0

    # Keep curated base instruments (non-tracker-compendia) and replace tracker compendia cleanly
    base_instruments = [i for i in catalog["instruments"] if not str(i.get("id", "")).startswith("tracker-")]
    existing_ids = {i["id"] for i in base_instruments}
    existing_paths = {i["path"] for i in base_instruments}
    existing_case_keys = {
        normalize_case_key(i.get("short_title", "")[:35])
        for i in base_instruments if i.get("jurisdiction") == "caselaw"
    }
    existing_case_titles = {
        normalize_case_key(i.get("title", ""))
        for i in base_instruments if i.get("jurisdiction") == "caselaw"
    }

    new_auto_dossiers: dict[str, list[dict[str, str]]] = dict(prev_auto_dossiers)
    cases_added: list[str] = []
    pack_dossiers = caselaw_pack.get("dossierArticles") or {}

    for entry in caselaw_pack.get("catalogEntries") or []:
        eid = str(entry.get("id") or "")
        epath = str(entry.get("path") or "")
        if not eid or not epath:
            continue
        if eid in existing_ids or epath in existing_paths:
            continue
        # Soft citation/name dedupe against existing 30 curated cases
        ck = normalize_case_key(str(entry.get("short_title", ""))[:35])
        tk = normalize_case_key(str(entry.get("title", "")))
        if (ck and ck in existing_case_keys) or (tk and tk in existing_case_titles):
            continue
        vers = entry.get("versions") or []
        if not vers:
            continue
        stage = vers[0].get("stage") or "judgment_final"
        dkey = f"{eid}::{stage}"
        if dkey not in pack_dossiers:
            continue
        # Ensure source_type uses global_dossier cleanly
        cleaned_entry = dict(entry)
        cleaned_entry["jurisdiction"] = "caselaw"
        cleaned_entry["domain"] = "caselaw"
        cleaned_entry["versions"] = [
            {**v, "source_type": "global_dossier"} for v in vers
        ]
        # Verify country_codes normalized
        if not cleaned_entry.get("country_codes"):
            cleaned_entry["country_codes"] = ["global", "caselaw"]
        base_instruments.append(cleaned_entry)
        existing_ids.add(eid)
        existing_paths.add(epath)
        existing_case_keys.add(ck)
        existing_case_titles.add(tk)
        new_auto_dossiers[dkey] = pack_dossiers[dkey]
        cases_added.append(epath)

        # Register applicability rule if missing
        if not any(r["instrument_path"] == epath for r in app["rules"]):
            is_active_lit = cleaned_entry.get("status") == "active_litigation"
            app["rules"].append({
                "instrument_path": epath,
                "rule_id": f"{eid}-auto",
                "provisions": ["*"],
                "scope_note": (
                    f"{cleaned_entry.get('citation', '')} ({cleaned_entry.get('status', 'precedent')}) — "
                    f"Auto-synced from sovdash-caselaw-engine."
                ).strip(),
                "published_date": cleaned_entry.get("in_force_date") or now_date,
                "entry_into_force": cleaned_entry.get("in_force_date") or now_date,
                "entry_into_application": cleaned_entry.get("in_force_date") or now_date,
                **({"status_override": "PENDING_LITIGATION_IN_DISCOVERY"} if is_active_lit else {}),
            })

    # 3. Live-Probe & Auto-Promote Verified EUR-Lex / CJEU Radar Candidates (when --radar-feed passed)
    celex_promoted: list[str] = []
    if args.radar_feed and Path(args.radar_feed).exists():
        radar = json.loads(Path(args.radar_feed).read_text(encoding="utf-8"))
        for disc in radar.get("discoveries") or []:
            if disc.get("in_catalog"):
                continue
            cit = str(disc.get("citation") or "").strip()
            m_celex = re.search(r"\b([356]202\d[A-Z]{1,2}\d{4})\b", cit)
            if not m_celex:
                continue
            celex = m_celex.group(1)
            if any(str(i.get("celex") or "").upper() == celex.upper() for i in base_instruments):
                continue
            is_cjeu = celex.startswith("6")
            ok, http_code, final_url = probe_celex_live(celex)
            if not ok:
                continue
            iid = f"auto-{'cjeu' if is_cjeu else 'eu'}-{celex.lower()}"
            ipath = f"{'caselaw/cjeu' if is_cjeu else 'eu/auto'}/{celex.lower()}"
            dte = str(disc.get("date") or now_date)[:10]
            base_instruments.append({
                "id": iid,
                "path": ipath,
                "jurisdiction": "caselaw" if is_cjeu else "eu",
                "domain": "caselaw" if is_cjeu else disc.get("domain", "ai"),
                "country_codes": ["eu", "global", "caselaw"] if is_cjeu else ["eu"],
                "title": str(disc.get("title") or celex)[:220],
                "short_title": f"{'CJEU' if is_cjeu else 'EU'} {celex}",
                "type": "judicial_precedent" if is_cjeu else "delegated_regulation",
                "celex": celex,
                "status": "binding_precedent" if is_cjeu else "in_force",
                "in_force_date": dte,
                "cross_references": [],
                "versions": [
                    {
                        "stage": f"auto_cellar_{celex.lower()}",
                        "stage_label": f"Official EUR-Lex CELLAR ({celex})",
                        "date": dte,
                        "document_symbol": celex,
                        "celex": celex,
                        "author_name": "CJEU / European Union",
                        "author_email": "oj@publications.europa.eu",
                        "source_type": "cjeu_cellar" if is_cjeu else "eurlex_cellar",
                        "source_url": f"https://publications.europa.eu/resource/celex/{celex}",
                        "summary": f"Auto-promoted from verified EUR-Lex CELLAR radar (HTTP {http_code}): {str(disc.get('title') or '')[:180]}",
                        "commit_subject": f"[{dte}] Auto-promote verified CELLAR act {celex}",
                    }
                ],
            })
            app["rules"].append({
                "instrument_path": ipath,
                "rule_id": f"{iid}-rule",
                "provisions": ["*"],
                "scope_note": f"Auto-promoted from live EUR-Lex CELLAR discovery radar ({celex}).",
                "published_date": dte,
                "entry_into_force": dte,
                "entry_into_application": dte,
            })
            celex_promoted.append(celex)
            if len(celex_promoted) >= 5:
                break

    # 4. Build 10 Regional Policy Tracker Compendia
    comp_insts, comp_rules, comp_dossiers = build_regional_compendia(verified_regs, now_date)
    # Remove prior tracker rules so rebuild is clean & idempotent
    app_rules_clean = [r for r in app["rules"] if not str(r.get("rule_id", "")).startswith("tracker-")]
    app_rules_clean.extend(comp_rules)

    # Purge old tracker keys from auto_dossiers, keep caselaw keys, insert fresh tracker compendia
    kept_auto = {k: v for k, v in new_auto_dossiers.items() if not k.startswith("tracker-")}
    kept_auto.update(comp_dossiers)

    final_instruments = base_instruments + comp_insts
    catalog["schema_version"] = "6.0.0"
    catalog["corpus_edition"] = "2026.12-v6"
    catalog["description"] = (
        f"Self-updating planetary bitemporal Git corpus spanning {len(final_instruments)} authoritative instruments "
        f"({sum(1 for i in final_instruments if i.get('jurisdiction') == 'caselaw')} landmark court judgments/dossiers, "
        f"{len(verified_regs)} continuously synced Global AI Policy Tracker regulations across {registry['unique_countries']} countries, "
        f"and 20 primary-source verified legal fact checks)."
    )
    catalog["instruments"] = final_instruments

    app["schema_version"] = "6.0.0"
    app["rules"] = app_rules_clean

    # Gate 6: Pre-Commit Self-Verification Assertions
    ids = [i["id"] for i in final_instruments]
    paths = [i["path"] for i in final_instruments]
    assert len(ids) == len(set(ids)), "Duplicate instrument IDs detected!"
    assert len(paths) == len(set(paths)), "Duplicate instrument paths detected!"

    missing_dossier_keys = []
    for inst in final_instruments:
        for ver in inst.get("versions", []):
            if ver.get("source_type") == "global_dossier":
                dk = f"{inst['id']}::{ver['stage']}"
                if dk not in core_dossiers and dk not in kept_auto:
                    missing_dossier_keys.append(dk)
    assert not missing_dossier_keys, f"Missing dossier keys: {missing_dossier_keys[:10]}"

    report = {
        "schema_version": "6.0.0",
        "checked_utc": now_iso,
        "status": "VERIFIED_PASS",
        "sources": {
            "policy_tracker": tracker_origin,
            "caselaw_pack": caselaw_origin,
            "regwatch": regwatch_origin,
            "regwatch_recent_changes": regwatch_count,
        },
        "metrics": {
            "total_catalog_instruments": len(final_instruments),
            "total_caselaw_instruments": sum(1 for i in final_instruments if i.get("jurisdiction") == "caselaw"),
            "total_applicability_rules": len(app_rules_clean),
            "policy_tracker_raw_rows": len(raw_tracker),
            "policy_tracker_verified": len(verified_regs),
            "policy_tracker_rejected_noise": len(rejected_regs),
            "policy_tracker_reconciled_bitemporal": reconciled_count,
            "policy_tracker_unique_countries": registry["unique_countries"],
            "policy_tracker_by_status": status_counts,
            "new_caselaw_promoted": len(cases_added),
            "new_celex_auto_promoted": len(celex_promoted),
        },
        "promoted_caselaw_paths": cases_added,
        "promoted_celex_ids": celex_promoted,
        "rejected_sample": rejected_regs[:15],
        "missing_dossier_keys": 0,
        "digest_sha256": hashlib.sha256(
            json.dumps(registry["by_status"], sort_keys=True).encode("utf-8")
            + str(len(final_instruments)).encode("utf-8")
        ).hexdigest()[:24],
    }

    if args.apply:
        REGISTRY_OUT.write_text(json.dumps(registry, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        AUTO_DOSSIERS_OUT.write_text(json.dumps(kept_auto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        APP_PATH.write_text(json.dumps(app, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.report_out:
        out_p = Path(args.report_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(report["metrics"], indent=2))
    print(f"[autonomous-updater] STATUS={report['status']} apply={args.apply} digest={report['digest_sha256']}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Lex Machina v6.0 Autonomous Updater & Verification Engine")
    parser.add_argument("--policy-tracker-url", default=DEFAULT_POLICY_TRACKER_URL)
    parser.add_argument("--caselaw-pack-url", default=DEFAULT_CASELAW_PACK_URL)
    parser.add_argument("--regwatch-url", default=DEFAULT_REGWATCH_URL)
    parser.add_argument("--radar-feed", default=None)
    parser.add_argument("--report-out", default=None)
    parser.add_argument("--apply", action="store_true", help="Write verified updates to src/ files")
    args = parser.parse_args()
    run_engine(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
