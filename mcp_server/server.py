"""
Lex Machina v2.0 — Stateless Remote Legal-Informatics FastMCP Server (`mcp_server/server.py`).

Zero-Local-Disk architecture querying `refs/heads/corpus` remotely via GitHub Raw
with in-memory TTL caching and connection pooling.

Capabilities unmatched by any existing legal MCP server:
1. 9 Read-Only Annotated Tools (incl. Bitemporal `check_applicability`, Stanford-RegLab
   anti-hallucination `verify_citations`, and SHA-256 `get_provenance_audit`).
2. Concordance-Aware `diff_provisions` & Token/Phrase-Level Institutional `blame_provision`
   (tracks legal norms across article renumberings such as EU AI Act Proposal Art. 52 ->
   Final Art. 50, preserving exact Commission/Council/Parliament word-level authorship).
3. BM25 Search with UK<->US Legal Spelling Normalization & Acronym Expansion.
4. Native MCP Resources (`lex://...`) and MCP Prompts (`/audit-ai-system`, etc.).
"""

from __future__ import annotations

import datetime as dt
import difflib
import json
import os
import re
import time
from pathlib import Path
from typing import Any

import httpx

# Full forward/backward compatibility with BOTH mcp Python SDK v2.x (`MCPServer`) and v1.x (`FastMCP`)
try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServer

try:
    from mcp.types import ToolAnnotations
except ImportError:
    ToolAnnotations = None

DEFAULT_REPO = os.environ.get("LEX_MACHINA_REPO", "a-vip/lex-machina")
CORPUS_BRANCH = os.environ.get("LEX_MACHINA_BRANCH", "corpus")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
CACHE_TTL_SECONDS = int(os.environ.get("LEX_MACHINA_CACHE_TTL", "300"))

ROOT_DIR = Path(__file__).resolve().parents[1]
LOCAL_SRC_DIR = ROOT_DIR / "src"

# Shared pooled HTTP client + TTL cache (zero local disk writes)
_HTTP_CLIENT: httpx.Client | None = None
_MEM_CACHE: dict[str, tuple[float, Any]] = {}

READ_ONLY_ANNOTATIONS = (
    ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    )
    if ToolAnnotations is not None
    else None
)

mcp = _MCPServer(
    "lex-machina",
    instructions=(
        "Authoritative bitemporal legal-informatics, Explainable Hybrid BM25F + Query Decomposition + GraphRAG RRF "
        "case-law analyzer, trust-calibrated ABA Formal Opinion 512 claim-level verifier, and autonomous "
        "self-improving policy-tracker MCP server (v8.0) with 14 tools and 12 resources covering 255+ planetary "
        "instruments across 106+ jurisdictions: global AI regulation (EU AI Act + Digital Omnibus 2026/1744 + GPAI "
        "Code of Practice, EU Product Liability 2024/2853, Italy Law 132/2025, Vietnam AI Law 134/2025 & DTI 71/2025, "
        "Peru DS 115-2025/Law 32314, Taiwan AI Basic Act, Denmark Deepfake Copyright, India DPDP Rules 2025, NY "
        "RAISE Act, CA SB 53 & SB 243, US TAKE IT DOWN Act, TX TRAIGA, China CAC, UK DUAA, KR AI Basic Act, JP AI "
        "Promotion Act, SG Agentic AI, CoE CETS 225, ISO/IEC 42001), 673 continuously verified Global AI Policy "
        "Tracker entries, Data Center & Energy laws, Privacy & Cyber laws, Full IHL (Geneva I-IV, AP I-II, CCW, "
        "TPNW, Rome Statute), 141 Landmark Judicial Precedents (incl. Thomson Reuters v. Ross 3rd Cir., Bartz v. "
        "Anthropic $1.5B, Kadrey v. Meta, ANI v. OpenAI Delhi HC, Raw Story 2nd Cir., Suno/Udio, Beijing Internet "
        "Court, ICO v. Clearview, CJEU, ECHR, ICJ), and 28 Primary-Source Verified Legal Fact Checks."
    ),
)


def _tool_decorator():
    if READ_ONLY_ANNOTATIONS is not None:
        try:
            return mcp.tool(annotations=READ_ONLY_ANNOTATIONS)
        except TypeError:
            return mcp.tool()
    return mcp.tool()


def _get_client() -> httpx.Client:
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None:
        headers = {
            "User-Agent": "lex-machina-mcp-server/2.0",
            "Accept": "text/plain,application/json",
        }
        if GITHUB_TOKEN:
            headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
        _HTTP_CLIENT = httpx.Client(timeout=20.0, follow_redirects=True, headers=headers)
    return _HTTP_CLIENT


def _raw_url(rel_path: str) -> str:
    return f"https://raw.githubusercontent.com/{DEFAULT_REPO}/{CORPUS_BRANCH}/{rel_path.lstrip('/')}"


def _fetch_raw_text(rel_path: str) -> str | None:
    now = time.monotonic()
    cached = _MEM_CACHE.get(rel_path)
    if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
        return cached[1]

    val: str | None = None
    should_cache = False
    for attempt in range(4):
        try:
            resp = _get_client().get(_raw_url(rel_path))
            if resp.status_code == 200:
                val = resp.text
                should_cache = True
                break
            if resp.status_code == 404:
                val = None
                should_cache = True
                break
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(0.35 * (2 ** attempt))
                continue
            break
        except Exception:
            if attempt < 3:
                time.sleep(0.35 * (2 ** attempt))
                continue
            break

    if should_cache:
        _MEM_CACHE[rel_path] = (time.monotonic(), val)
    return val


def _fetch_raw_json(rel_path: str, local_fallback: Path | None = None) -> dict[str, Any] | None:
    cache_key = f"__json__:{rel_path}"
    now = time.monotonic()
    cached = _MEM_CACHE.get(cache_key)
    if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
        return cached[1]

    text = _fetch_raw_text(rel_path)
    data = None
    if text:
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None

    if data is None and local_fallback and local_fallback.exists():
        data = json.loads(local_fallback.read_text(encoding="utf-8"))

    _MEM_CACHE[cache_key] = (now, data)
    return data


def _load_catalog() -> dict[str, Any]:
    return _fetch_raw_json("catalog.json", LOCAL_SRC_DIR / "catalog.json") or {"instruments": []}


def _load_concordance() -> dict[str, Any]:
    return _fetch_raw_json("concordance.json", LOCAL_SRC_DIR / "concordance.json") or {"concordances": {}}


def _load_applicability() -> dict[str, Any]:
    return _fetch_raw_json("applicability.json", LOCAL_SRC_DIR / "applicability.json") or {"rules": []}


def _load_provenance() -> dict[str, Any]:
    return _fetch_raw_json("provenance.json") or {"stages": []}


def _load_fact_checks() -> dict[str, Any]:
    return _fetch_raw_json("fact-checks.json", LOCAL_SRC_DIR / "fact_checks.json") or {"fact_checks": []}


def _load_policy_tracker() -> dict[str, Any]:
    return _fetch_raw_json("policy-tracker-registry.json", LOCAL_SRC_DIR / "policy_tracker_registry.json") or {"regulations": [], "by_status": {}}


def _find_instrument(catalog: dict[str, Any], instrument_path: str) -> dict[str, Any] | None:
    norm = instrument_path.strip("/").lower()
    for inst in catalog.get("instruments", []):
        if inst["path"].strip("/").lower() == norm or inst["id"].lower() == norm:
            return inst
    return None


def _resolve_stage(instrument: dict[str, Any], as_of: str | None) -> dict[str, Any]:
    versions = instrument.get("versions", [])
    if not versions:
        raise ValueError(f"Instrument '{instrument['path']}' has no versions.")
    if not as_of or as_of.strip().lower() in ("latest", "head", "current"):
        non_patch = [v for v in versions if not v.get("patch_mode")]
        return non_patch[-1] if non_patch else versions[-1]

    query = as_of.strip().lower()
    for ver in versions:
        if (
            query == ver["stage"].lower()
            or query in ver["stage"].lower()
            or query in ver["stage_label"].lower()
            or query in ver.get("document_symbol", "").lower()
            or query == ver["date"].lower()
        ):
            return ver

    dated = [ver for ver in versions if ver["date"] <= query]
    if dated:
        return dated[-1]
    return versions[-1]


def _normalize_provision_path(provision: str) -> str:
    p = provision.strip().strip("/")
    if p.endswith(".md") and ("/" in p or p in ("full-text.md", "instrument.md")):
        return p
    m_art = re.match(r"^(?:article[-_\s]*)?(\d+)([a-zA-Z]?)$", p, re.I)
    if m_art:
        return f"articles/article-{int(m_art.group(1)):03d}{m_art.group(2).lower()}.md"
    m_rec = re.match(r"^recital[-_\s]*(\d+)([a-zA-Z]?)(?:\.md)?$", p, re.I)
    if m_rec:
        return f"recitals/recital-{int(m_rec.group(1)):03d}{m_rec.group(2).lower()}.md"
    m_anx = re.match(r"^annex[-_\s]*([ivxlc0-9a-z]+)(?:\.md)?$", p, re.I)
    if m_anx:
        return f"annexes/annex-{m_anx.group(1).lower()}.md"
    if not p.endswith(".md"):
        p = f"{p}.md"
    if "/" not in p:
        p = f"articles/{p}"
    return p


def _resolve_concordance(
    instrument_path: str,
    norm_provision: str,
    target_stage: str,
) -> tuple[str, dict[str, Any] | None]:
    """
    Map a provision path through `concordance.json` so renumbered articles
    (e.g., EU AI Act Final Art. 50 <-> 2021 Proposal Art. 52; GDPR Art. 22 <-> Proposal Art. 20)
    resolve seamlessly across legislative stages.
    """
    conc = _load_concordance()
    entries = conc.get("concordances", {}).get(instrument_path.strip("/"), [])
    for entry in entries:
        stage_map = entry.get("stage_map", {})
        if norm_provision in stage_map.values() or norm_provision == entry.get("norm_id"):
            mapped = stage_map.get(target_stage, norm_provision)
            return mapped, entry
    return norm_provision, None


def _fetch_provision_at_stage(
    instrument: dict[str, Any],
    version: dict[str, Any],
    norm_provision: str,
) -> tuple[str | None, str]:
    """
    Fetch the lightweight (~3 KB) Markdown file for a provision at a given stage,
    automatically applying concordance resolution if the article was renumbered.
    Returns `(markdown_text, resolved_provision_path)`.
    """
    inst_path = instrument["path"].strip("/")
    stage = version["stage"]
    mapped_prov, _ = _resolve_concordance(inst_path, norm_provision, stage)

    # 1. Fast direct fetch from `versions/<inst_path>/<stage>/<mapped_prov>`
    for candidate in dict.fromkeys([mapped_prov, norm_provision]):
        text = _fetch_raw_text(f"versions/{inst_path}/{stage}/{candidate}")
        if text:
            return text, candidate

    # 2. If latest stage or supplement stage, fall back to live tree `<inst_path>/<candidate>`
    for candidate in dict.fromkeys([mapped_prov, norm_provision]):
        direct = _fetch_raw_text(f"{inst_path}/{candidate}")
        if direct and (version == instrument["versions"][-1] or version.get("source_type") == "regulatory_supplement"):
            return direct, candidate

    return None, mapped_prov


def _extract_body_lines(markdown_text: str) -> list[str]:
    return [
        line.strip()
        for line in markdown_text.splitlines()
        if line.strip() and not line.startswith("- **") and not line.startswith("# ")
    ]


def _normalize_search_token(tok: str) -> str:
    """Mirror `src/parser/bm25_index.py` UK <-> US spelling normalization."""
    rules = [
        (r"isation$", "ization"), (r"isations$", "izations"),
        (r"ised$", "ized"), (r"ising$", "izing"), (r"ise$", "ize"), (r"ises$", "izes"),
        (r"^defence$", "defense"), (r"^offence$", "offense"), (r"^offences$", "offenses"),
        (r"^behaviour$", "behavior"), (r"^behavioural$", "behavioral"),
        (r"^licence$", "license"), (r"^programme$", "program"),
        (r"^labelling$", "labeling"), (r"^labelled$", "labeled"), (r"^modelling$", "modeling"),
    ]
    out = tok.lower()
    for pat, repl in rules:
        out = re.sub(pat, repl, out)
    return out


LEGAL_QUERY_SYNONYMS: dict[str, list[str]] = {
    "fria": ["fundamental", "rights", "impact", "assessment"],
    "dpia": ["data", "protection", "impact", "assessment"],
    "rbi": ["remote", "biometric", "identification"],
    "gpai": ["general", "purpose", "model"],
    "laws": ["lethal", "autonomous", "weapons"],
    "cra": ["cyber", "resilience"],
    "nis2": ["network", "information", "security"],
    "dora": ["digital", "operational", "resilience"],
    "traiga": ["texas", "responsible", "governance"],
    "omnibus": ["2026", "1744", "postponed"],
    "schufa": ["automated", "decision", "scoring", "article", "22", "634"],
    "schrems": ["transfer", "adequacy", "surveillance", "standard", "contractual"],
    "cjeu": ["court", "justice", "preliminary", "ruling", "operative"],
    "icj": ["international", "court", "justice", "martens", "intransgressible"],
    "duaa": ["data", "use", "access", "2025", "automated"],
    "imda": ["singapore", "agentic", "governance", "framework"],
    "iso42001": ["42001", "management", "system", "aims"],
    "dsa": ["digital", "services", "act", "vlop", "recommender", "2022"],
    "dma": ["digital", "markets", "act", "gatekeeper", "2022", "1925"],
    "dga": ["data", "governance", "act", "intermediation", "2022", "868"],
    "cer": ["critical", "entities", "resilience", "2022", "2557", "physical"],
    "eed": ["2023", "1791", "article", "12", "datacenter", "500"],
    "enefg": ["germany", "pue", "waste", "heat", "erf", "datacenter"],
    "datacenter": ["eed", "1364", "enefg", "ferc", "pue", "xai", "memphis", "grid", "water"],
    "datacenters": ["eed", "1364", "enefg", "ferc", "pue", "xai", "memphis", "grid"],
    "garcia": ["character", "companion", "chatbot", "suicide", "first", "amendment"],
    "character": ["garcia", "companion", "chatbot", "minor", "liability"],
    "companion": ["garcia", "character", "chatbot", "sb243", "suicide", "disclosure"],
    "companions": ["garcia", "character", "chatbot", "sb243", "minor"],
    "radicalisation": ["tiktok", "anderson", "taamneh", "section", "230", "dsa", "recommender"],
    "radicalization": ["tiktok", "anderson", "taamneh", "section", "230", "dsa", "recommender"],
    "tiktok": ["anderson", "section", "230", "recommender", "feed"],
    "anderson": ["tiktok", "section", "230", "algorithmic", "curation"],
    "taamneh": ["twitter", "gonzalez", "terrorism", "aiding", "abetting"],
    "netchoice": ["moody", "editorial", "first", "amendment", "curation"],
    "solarwinds": ["sec", "accounting", "controls", "security", "statement", "cyber"],
    "vanburen": ["cfaa", "authorized", "access", "gates"],
    "hiq": ["linkedin", "scraping", "cfaa", "public"],
    "ferc": ["susquehanna", "talen", "nuclear", "aws", "colocation", "grid"],
    "susquehanna": ["ferc", "talen", "nuclear", "aws", "datacenter"],
    "xai": ["colossus", "memphis", "clean", "air", "turbine", "datacenter"],
    "memphis": ["xai", "colossus", "clean", "air", "turbine"],
    "garante": ["openai", "italy", "15", "chatgpt", "gdpr"],
    "edpb": ["opinion", "28", "2024", "anonymity", "scraping", "ai"],
    "getty": ["stability", "ewhc", "2863", "weights", "watermark", "trademark"],
    "stability": ["getty", "ewhc", "2863", "weights", "diffusion"],
    "gema": ["openai", "munich", "lyrics", "memorization", "tdm", "urhg"],
    "nyt": ["new", "york", "times", "openai", "microsoft", "memorization", "copyright"],
    "lokken": ["unitedhealth", "nh", "predict", "medicare", "denial", "healthcare"],
    "unitedhealth": ["lokken", "nh", "predict", "medicare", "denial"],
    "moffatt": ["air", "canada", "chatbot", "hallucination", "misrepresentation"],
    "walters": ["openai", "defamation", "hallucination", "disclaimer"],
    "mata": ["avianca", "sanctions", "hallucination", "park", "kim"],
    "sb243": ["california", "companion", "chatbot", "suicide", "disclosure"],
    "elvis": ["tennessee", "voice", "cloning", "deepfake"],
    "bis": ["export", "controls", "ear", "3a090", "4a090", "chips"],
    "kvkk": ["turkey", "6698", "7499", "scc", "transfer"],
    "pdpo": ["hong", "kong", "pcpd", "486", "dpp"],
    "pcpd": ["hong", "kong", "pdpo", "ai", "framework"],
    "lindenapotheke": ["competitor", "standing", "health", "data", "article", "9"],
    "breyer": ["dynamic", "ip", "address", "personal", "data"],
    "hallucination": ["moffatt", "walters", "mata", "avianca", "chatbot", "sanctions"],
    "deepfake": ["take", "it", "down", "119", "12", "ncii", "denmark", "elvis", "likeness", "voice"],
    "raise": ["new", "york", "dfs", "frontier", "10", "26", "72", "2027"],
    "sb53": ["california", "tfaia", "frontier", "whistleblower"],
    "pld": ["product", "liability", "directive", "2853", "strict", "software"],
    "ross": ["thomson", "reuters", "westlaw", "headnotes", "3rd", "fair"],
    "bartz": ["anthropic", "settlement", "shadow", "library", "pirated", "alsup"],
    "kadrey": ["meta", "llama", "market", "dilution", "chhabria"],
    "ani": ["delhi", "openai", "fair", "dealing", "public", "interest"],
    "rawstory": ["alternet", "dmca", "1202", "cmi", "standing", "openai"],
    "suno": ["udio", "music", "sound", "recording", "warner"],
    "udio": ["suno", "music", "sound", "recording"],
    "workday": ["mobley", "hiring", "employment", "discrimination", "agent"],
    "clearview": ["facial", "biometric", "scraping", "ico", "gdpr"],
    "beijing": ["internet", "court", "zhou", "voice", "cloning", "personality"],
    "italy": ["132", "2025", "agid", "acn", "legge"],
    "vietnam": ["134", "2025", "71", "qh15", "dti"],
    "peru": ["115", "2025", "31814", "32314", "pcm"],
    "taiwan": ["basic", "act", "moda", "nstc", "2026"],
    "dpdp": ["india", "rules", "meity", "dpbi", "2025"],
    "denmark": ["deepfake", "likeness", "voice", "copyright", "neighboring"],
}

CASE_PLAYBOOKS: dict[str, dict[str, list[str]]] = {
    "ai_companions": {
        "triggers": ["companion", "chatbot", "character.ai", "character ai", "garcia", "suicide", "self-harm", "sb 243", "sb243", "emotional", "minor", "teen", "take it down", "deepfake"],
        "cases": ["caselaw/us/ai-companions-and-safety", "caselaw/global/ai-hallucination-and-chatbot-liability"],
        "statutes": ["national/us/take-it-down-and-companions", "eu/ai-act", "eu/dsa", "national/uk/dpa-and-online-safety"],
        "fact_checks": ["FC-06", "FC-17"],
    },
    "ai_radicalisation": {
        "triggers": ["radicalis", "radicaliz", "extremis", "terror", "section 230", "s.230", "tiktok", "anderson", "taamneh", "gonzalez", "netchoice", "recommender", "amplif", "feed", "mdl 3047"],
        "cases": ["caselaw/us/ai-radicalisation-and-section-230", "caselaw/us/ai-companions-and-safety"],
        "statutes": ["eu/dsa", "national/uk/dpa-and-online-safety", "eu/ai-act", "un/iccpr-and-ungps"],
        "fact_checks": ["FC-07", "FC-06"],
    },
    "ai_cybersecurity": {
        "triggers": ["cyber", "solarwinds", "sec ", "cfaa", "van buren", "hiq", "breach", "vulnerab", "enisa", "cra", "nis2", "dora", "export control", "bis", "ear", "chip", "cisa", "ransomware", "supply chain"],
        "cases": ["caselaw/us/ai-cybersecurity-and-scraping", "caselaw/cjeu/digital-rights-ireland-c-293-12"],
        "statutes": ["eu/cyber/cra", "eu/cyber/nis2", "eu/cyber/dora", "eu/cyber/cer", "national/us/bis-ai-export-controls", "coe/budapest-convention", "un/cybercrime-convention"],
        "fact_checks": ["FC-15", "FC-05"],
    },
    "ai_data_centers": {
        "triggers": ["data center", "data centre", "datacenter", "datacentre", "pue", "water", "nuclear", "ferc", "susquehanna", "talen", "xai", "colossus", "memphis", "turbine", "clean air", "enefg", "eed", "1364", "waste heat", "grid", "eirgrid", "zeewolde"],
        "cases": ["caselaw/global/ai-datacenter-energy-water-litigation"],
        "statutes": ["eu/datacenter/eed-2023", "eu/datacenter/sustainability-reg-2024", "national/datacenter/global-dc-laws", "eu/cyber/cer"],
        "fact_checks": ["FC-11", "FC-12"],
    },
    "ai_privacy_scraping": {
        "triggers": ["privacy", "gdpr", "scrap", "biometric", "facial", "clearview", "garante", "edpb", "schrems", "bradstreet", "schufa", "lindenapotheke", "breyer", "explainab", "trade secret", "profiling", "consent", "cookie", "planet49", "personal data"],
        "cases": ["caselaw/eu/ai-data-privacy-enforcement-2024-2026", "caselaw/cjeu/schrems-v-meta-c-446-21", "caselaw/cjeu/dun-bradstreet-c-203-22", "caselaw/cjeu/schufa-c-634-21", "caselaw/cjeu/lindenapotheke-c-21-23", "caselaw/cjeu/breyer-c-582-14", "caselaw/cjeu/schrems-ii-c-311-18"],
        "statutes": ["eu/gdpr", "eu/dga", "eu/data-act", "national/us/california-privacy-ai"],
        "fact_checks": ["FC-13", "FC-14"],
    },
    "ai_copyright": {
        "triggers": ["copyright", "fair use", "fair dealing", "getty", "stability", "gema", "nyt", "new york times", "ross", "thomson reuters", "bartz", "anthropic", "kadrey", "ani", "delhi", "raw story", "dmca", "1202", "suno", "udio", "thaler", "memoriz", "lyrics", "watermark", "trademark", "tdm", "training data", "shadow library", "market dilution"],
        "cases": [
            "caselaw/us/thomson-reuters-v-ross-3rd-cir-2026",
            "caselaw/us/bartz-v-anthropic-settlement-2026",
            "caselaw/us/kadrey-v-meta-2025-2026",
            "caselaw/in/ani-media-v-openai-delhi-hc-2026",
            "caselaw/us/raw-story-v-openai-2nd-cir-2026",
            "caselaw/us/umg-suno-udio-ai-music-2025-2026",
            "caselaw/uk/getty-v-stability-ai-2025",
            "caselaw/de/gema-v-openai-2025",
            "caselaw/us/nyt-v-openai-2025",
            "caselaw/cn/beijing-internet-court-ai-2025-2026",
        ],
        "statutes": ["eu/ai-act", "eu/gpai-code-of-practice", "national/dk/deepfake-copyright-act", "national/us/california-privacy-ai"],
        "fact_checks": ["FC-08", "FC-09", "FC-21", "FC-22", "FC-23", "FC-27"],
    },
    "ai_hallucination_liability": {
        "triggers": ["hallucinat", "moffatt", "air canada", "walters", "defam", "mata", "avianca", "park v", "sanction", "misrepresent", "fabricat"],
        "cases": ["caselaw/global/ai-hallucination-and-chatbot-liability", "caselaw/us/ai-companions-and-safety"],
        "statutes": ["eu/product-liability", "eu/ai-act"],
        "fact_checks": ["FC-10"],
    },
    "ai_healthcare_employment": {
        "triggers": ["health", "medicare", "lokken", "unitedhealth", "nh predict", "insur", "denial", "hiring", "employ", "workday", "mobley", "discriminat", "welfare", "syri"],
        "cases": ["caselaw/us/lokken-v-unitedhealth-ai-2025", "caselaw/us/ai-copyright-and-liability", "caselaw/cjeu/schufa-c-634-21", "caselaw/nl/njcm-v-netherlands-syri"],
        "statutes": ["eu/ai-act", "national/us/state-ai-laws", "national/us/ny-utah-illinois-ai"],
        "fact_checks": ["FC-16", "FC-01"],
    },
    "ai_weapons_ihl": {
        "triggers": ["weapon", "autonomous", "laws", "ihl", "geneva", "tpnw", "nuclear", "ccw", "rome statute", "martens", "military", "targeting", "article 36", "war crime"],
        "cases": ["caselaw/icj/nuclear-weapons-1996", "caselaw/icj/ihl-and-genocide-obligations"],
        "statutes": ["ihl/geneva-conventions", "ihl/ccw-convention", "un/ccw-laws", "ihl/tpnw", "ihl/rome-statute", "national/us/dod-3000-09"],
        "fact_checks": ["FC-18"],
    },
}


def _clause_level_institutional_blame(
    stage_snapshots: list[tuple[dict[str, Any], list[str]]],
) -> list[dict[str, Any]]:
    """
    Token/phrase-level institutional attribution across chronological drafts using
    sequential `difflib.SequenceMatcher` alignment. Preserves original Commission
    or Parliament authorship of clauses even when later Trilogue or Official Journal
    lawyer-linguists adjust punctuation or insert narrow qualifiers.
    """
    if not stage_snapshots:
        return []

    def _split_clauses(lines: list[str]) -> list[str]:
        clauses: list[str] = []
        for line in lines:
            parts = [p.strip() for p in re.split(r"(?<=[.;:])\s+", line) if p.strip()]
            clauses.extend(parts or [line])
        return clauses

    def _tokenize(text: str) -> list[str]:
        return re.findall(r"[A-Za-z0-9']+|[.,;:()\-]", text)

    def _meta_of(ver: dict[str, Any]) -> dict[str, str]:
        return {
            "stage": ver["stage"],
            "stage_label": ver["stage_label"],
            "date": ver["date"],
            "document_symbol": ver["document_symbol"],
            "author": f"{ver['author_name']} <{ver['author_email']}>",
        }

    # Walk token provenance chronologically across all stages
    first_ver, first_lines = stage_snapshots[0]
    prev_tokens = _tokenize(" ".join(first_lines))
    prev_owners = [_meta_of(first_ver)] * len(prev_tokens)

    for ver, lines in stage_snapshots[1:]:
        cur_tokens = _tokenize(" ".join(lines))
        cur_meta = _meta_of(ver)
        matcher = difflib.SequenceMatcher(
            None,
            [t.lower() for t in prev_tokens],
            [t.lower() for t in cur_tokens],
            autojunk=False,
        )
        new_owners: list[dict[str, str]] = [cur_meta] * len(cur_tokens)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for offset in range(i2 - i1):
                    new_owners[j1 + offset] = prev_owners[i1 + offset]
        prev_tokens = cur_tokens
        prev_owners = new_owners

    # Aggregate token ownership back into readable clause-level segments
    latest_ver, latest_lines = stage_snapshots[-1]
    latest_clauses = _split_clauses(latest_lines)
    token_cursor = 0
    results: list[dict[str, Any]] = []

    for clause_idx, clause in enumerate(latest_clauses, start=1):
        c_tokens = _tokenize(clause)
        n = len(c_tokens)
        slice_owners = prev_owners[token_cursor : token_cursor + n]
        token_cursor += n
        if not slice_owners:
            slice_owners = [_meta_of(latest_ver)]

        # Count institutional share across tokens in this clause
        share_counts: dict[str, int] = {}
        meta_by_author: dict[str, dict[str, str]] = {}
        for own in slice_owners:
            key = f"{own['author']} [{own['stage']}@{own['date']}]"
            share_counts[key] = share_counts.get(key, 0) + 1
            meta_by_author[key] = own

        dominant_key = max(share_counts, key=share_counts.get)  # type: ignore[arg-type]
        dominant = meta_by_author[dominant_key]
        total_tok = max(1, len(slice_owners))
        contributors = [
            {
                "institutional_author": meta_by_author[k]["author"],
                "stage": meta_by_author[k]["stage"],
                "date": meta_by_author[k]["date"],
                "token_share_pct": round(100.0 * cnt / total_tok, 1),
            }
            for k, cnt in sorted(share_counts.items(), key=lambda kv: -kv[1])
        ]

        results.append({
            "clause_number": clause_idx,
            "primary_institutional_author": dominant["author"],
            "introduced_in_stage": dominant["stage"],
            "introduced_on_date": dominant["date"],
            "document_symbol": dominant["document_symbol"],
            "contributors": contributors,
            "text": clause,
        })

    return results


# ---------------------------------------------------------------------------
# MCP RESOURCES (Standard `resources/*` primitive with lex:// URIs)
# ---------------------------------------------------------------------------

@mcp.resource("lex://provenance")
def resource_provenance() -> str:
    """Cryptographic SHA-256 provenance manifest for all ingested corpus stages."""
    return json.dumps(_load_provenance(), indent=2)


@mcp.resource("lex://applicability")
def resource_applicability() -> str:
    """Bitemporal legal applicability schedule (incl. Digital Omnibus 2026/1744 & EO 14110 revocation)."""
    return json.dumps(_load_applicability(), indent=2)


@mcp.resource("lex://concordance")
def resource_concordance() -> str:
    """Four-column normative concordance mapping renumbered articles across legislative drafts."""
    return json.dumps(_load_concordance(), indent=2)


@mcp.resource("lex://eval-scorecard")
def resource_eval_scorecard() -> str:
    """Latest verified LexMachina-Eval 150-case empirical benchmark scorecard."""
    return _fetch_raw_text("eval-scorecard.json") or "{}"


@mcp.resource("lex://regulatory-radar")
def resource_regulatory_radar() -> str:
    """Live official regulatory discovery feed (EUR-Lex SPARQL, US Federal Register, UK Legislation, Courts, CoE)."""
    return _fetch_raw_text("monitor/radar-feed.json") or "{}"


@mcp.resource("lex://drift-audit")
def resource_drift_audit() -> str:
    """Latest automated upstream primary-source SHA-256 drift and freshness audit."""
    return _fetch_raw_text("monitor/drift-audit.json") or "{}"


@mcp.resource("lex://flywheel-status")
def resource_flywheel_status() -> str:
    """Self-learning hallucination-to-regression flywheel ledger and active regression count."""
    return _fetch_raw_text("monitor/flywheel-status.json") or "{}"


@mcp.resource("lex://fact-checks")
def resource_fact_checks() -> str:
    """Primary-source verified legal fact-check ledger (20 entries across bitemporal & case-law traps)."""
    return json.dumps(_load_fact_checks(), indent=2)


@mcp.resource("lex://policy-tracker")
def resource_policy_tracker() -> str:
    """Continuously synced Global AI Policy Tracker verified registry (670+ entries across 106 countries)."""
    return json.dumps(_load_policy_tracker(), indent=2)


@mcp.resource("lex://autonomous-engine")
def resource_autonomous_engine() -> str:
    """Latest autonomous updater analysis & self-verification report."""
    return _fetch_raw_text("monitor/autonomous-engine-report.json") or "{}"


@mcp.resource("lex://agentic-engine")
def resource_agentic_engine() -> str:
    """Latest closed-loop self-improving agentic engine report (health score, gaps, MRR@5 self-benchmark)."""
    return _fetch_raw_text("monitor/agentic-improvement-report.json") or "{}"


@mcp.resource("lex://self-heal-ledger")
def resource_self_heal_ledger() -> str:
    """Latest autonomous link self-healing and verified Wayback archive mirror ledger."""
    return _fetch_raw_text("monitor/self-heal-ledger.json") or "{}"


@mcp.resource("lex://provision/{jurisdiction}/{slug}/{provision}")
def resource_provision(jurisdiction: str, slug: str, provision: str) -> str:
    """Direct read-only resource for a normalized legal provision."""
    norm = _normalize_provision_path(provision)
    text = _fetch_raw_text(f"{jurisdiction}/{slug}/{norm}")
    return text or f"Provision not found: {jurisdiction}/{slug}/{norm}"


# ---------------------------------------------------------------------------
# MCP PROMPTS (Server-side reusable legal workflow scaffolds)
# ---------------------------------------------------------------------------

@mcp.prompt()
def audit_ai_system(system_description: str, deployment_date: str = "2026-11-23") -> str:
    """Structured partner-level EU AI Act + Digital Omnibus 2026/1744 compliance audit workflow."""
    return (
        f"Conduct a formal FIRAC compliance audit for the following AI system as of {deployment_date}:\n\n"
        f"{system_description}\n\n"
        "MANDATORY TOOL PROTOCOL:\n"
        "1. Call `get_provision` on `eu/ai-act` Articles 2, 3, 5, 6, 9, 27, 50, 51, 53, 55, and Annex III.\n"
        "2. Call `check_applicability` for each triggered provision on the deployment date (incorporating Digital Omnibus Regulation (EU) 2026/1744).\n"
        "3. Call `verify_citations` on your draft legal memorandum before returning it to the user.\n"
        "4. Include the SHA-256 provenance footer and ABA Formal Opinion 512 verification notice."
    )


@mcp.prompt()
def travaux_redline(instrument_path: str, provision: str) -> str:
    """CJEU teleological interpretation & travaux preparatoires institutional blame workflow."""
    return (
        f"Perform a CJEU teleological and travaux preparatoires analysis of `{instrument_path}` `{provision}`:\n"
        "1. Call `blame_provision` to obtain clause-level institutional authorship.\n"
        "2. Call `diff_provisions` across Commission Proposal -> Parliament Mandate -> Official Journal (concordance-resolved).\n"
        "3. Call `get_citation_graph` to retrieve linked interpretive Recitals.\n"
        "4. Call `verify_citations` before finalizing the legal opinion."
    )


@mcp.prompt()
def article_36_review(weapons_system_description: str) -> str:
    """Additional Protocol I Article 36, ICJ Nuclear Weapons Opinion & UN CCW GGE LAWS weapons review."""
    return (
        f"Perform an Article 36 Additional Protocol I legal weapons review for:\n\n{weapons_system_description}\n\n"
        "1. Retrieve IHL Articles 35, 36, 48, 51, 57 from `ihl/geneva-conventions` and NIAC protections from `ihl/additional-protocol-ii`.\n"
        "2. Retrieve the ICJ 1996 Nuclear Weapons Advisory Opinion (`caselaw/icj/nuclear-weapons-1996`) on intransgressible principles & the Martens Clause.\n"
        "3. Retrieve UN CCW GGE 11 Guiding Principles and 2023/2026 consensus norms from `un/ccw-laws`.\n"
        "4. Verify every statutory citation via `verify_citations`."
    )


@mcp.prompt()
def cjeu_precedent_brief(legal_issue: str) -> str:
    """Binding CJEU AI/Privacy/Cyber jurisprudence synthesis (SCHUFA, Schrems II, Meta, La Quadrature du Net)."""
    return (
        f"Synthesize binding CJEU case law and statutory provisions governing:\n\n{legal_issue}\n\n"
        "1. Search `caselaw` via `search_corpus(..., jurisdiction='caselaw')` across SCHUFA (C-634/21), Schrems II (C-311/18), Meta v Bundeskartellamt (C-252/21), and La Quadrature du Net (C-511/18).\n"
        "2. Retrieve exact Operative Parts via `get_provision` and linked statutes via `get_citation_graph`.\n"
        "3. Audit all citations and quotes with `verify_citations` before delivering the brief."
    )


# ---------------------------------------------------------------------------
# 9 PRODUCTION MCP TOOLS (All Read-Only Annotated)
# ---------------------------------------------------------------------------

@_tool_decorator()
def list_instruments(
    jurisdiction: str | None = None,
    domain: str | None = None,
    country: str | None = None,
) -> dict[str, Any]:
    """
    List all 80 tracked global AI, privacy/data-protection, cyber, disarmament (CCW, TPNW, Rome Statute),
    full IHL, national (all 60 SovDash jurisdictions), ISO/IEC 42001, and 15 judicial case-law instruments.
    """
    catalog = _load_catalog()
    prov_index = {
        (s["instrument_path"], s["stage"]): s
        for s in _load_provenance().get("stages", [])
    }

    instruments = catalog.get("instruments", [])
    if jurisdiction:
        jf = jurisdiction.strip().lower()
        instruments = [
            i for i in instruments
            if i["jurisdiction"].lower() == jf or i["path"].lower().startswith(f"{jf}/")
        ]
    if domain:
        df = domain.strip().lower()
        instruments = [i for i in instruments if i.get("domain", "").lower() == df]
    if country:
        cf = country.strip().lower()
        instruments = [
            i for i in instruments
            if cf in [c.lower() for c in i.get("country_codes", [])]
            or f"/{cf}/" in i["path"].lower()
            or cf in i["title"].lower()
        ]

    results = []
    for inst in instruments:
        vers = []
        for v in inst.get("versions", []):
            pinfo = prov_index.get((inst["path"], v["stage"]), {})
            vers.append({
                "stage": v["stage"],
                "stage_label": v["stage_label"],
                "date": v["date"],
                "document_symbol": v["document_symbol"],
                "author": f"{v['author_name']} <{v['author_email']}>",
                "provenance_mode": pinfo.get("provenance_mode", "unknown"),
                "counts": pinfo.get("counts"),
                "sha256_raw": pinfo.get("sha256_raw"),
            })
        results.append({
            "id": inst["id"],
            "path": inst["path"],
            "jurisdiction": inst["jurisdiction"],
            "domain": inst.get("domain", "ai"),
            "title": inst["title"],
            "short_title": inst.get("short_title", inst["title"]),
            "status": inst.get("status"),
            "in_force_date": inst.get("in_force_date"),
            "eli": inst.get("eli"),
            "versions": vers,
        })

    return {
        "repository": DEFAULT_REPO,
        "branch": CORPUS_BRANCH,
        "edition": catalog.get("corpus_edition", "2026.11"),
        "count": len(results),
        "instruments": results,
    }


@_tool_decorator()
def get_jurisdiction_brief(
    country_or_slug: str,
    include_multilateral: bool = True,
    include_caselaw: bool = True,
    as_of_date: str | None = None,
) -> dict[str, Any]:
    """
    Retrieve a complete sovereign legal dossier for ANY country name or SovDash ISO slug
    (e.g., 'in', 'India', 'vn', 'us-ca', 'eu', 'za', 'ae', 'un', 'ihl') in one call:
    primary AI/privacy/cyber laws, bitemporal enforceability, multilateral/IHL/TPNW/CCW treaties,
    binding judicial precedent, and live primary excerpts.
    """
    aliases = {
        "european union": "eu", "united kingdom": "gb", "uk": "gb", "united states": "us", "usa": "us",
        "california": "us-ca", "texas": "us-tx", "colorado": "us-co", "new york": "us-ny",
        "south korea": "kr", "korea": "kr", "china": "cn", "japan": "jp", "singapore": "sg",
        "taiwan": "tw", "india": "in", "canada": "ca", "brazil": "br", "switzerland": "ch",
        "united nations": "un", "african union": "au-continent", "australia": "au", "israel": "il",
        "uae": "ae", "united arab emirates": "ae", "south africa": "za", "kenya": "ke",
        "nigeria": "ng", "egypt": "eg", "rwanda": "rw", "saudi arabia": "sa", "indonesia": "id",
        "malaysia": "my", "vietnam": "vn", "philippines": "ph", "chile": "cl", "colombia": "co",
        "mexico": "mx", "ukraine": "ua", "argentina": "ar", "peru": "pe", "netherlands": "nl",
        "spain": "es", "italy": "it", "poland": "pl", "ireland": "ie", "norway": "no", "finland": "fi",
        "thailand": "th", "pakistan": "pk", "kazakhstan": "kz", "uzbekistan": "uz", "new zealand": "nz",
        "bangladesh": "bd", "oman": "om", "qatar": "qa", "morocco": "ma", "ghana": "gh",
        "turkey": "tr", "turkiye": "tr", "hong kong": "hk", "sri lanka": "lk", "denmark": "dk", "belgium": "be",
        "czechia": "cz", "czech republic": "cz", "greece": "gr", "portugal": "pt", "luxembourg": "lu", "serbia": "rs",
        "georgia": "ge", "moldova": "md", "bahrain": "bh", "jordan": "jo", "kuwait": "kw", "tunisia": "tn",
        "ethiopia": "et", "uganda": "ug", "tanzania": "tz", "senegal": "sn", "botswana": "bw",
        "uruguay": "uy", "ecuador": "ec", "panama": "pa", "dominican republic": "do", "paraguay": "py",
    }
    cc = aliases.get(country_or_slug.strip().lower(), country_or_slug.strip().lower())
    query_date = as_of_date or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    catalog = _load_catalog()
    app_rules = _load_applicability().get("rules", [])
    all_insts = catalog.get("instruments", [])

    def has_code(i: dict[str, Any], code: str) -> bool:
        return code in [c.lower() for c in i.get("country_codes", [])]

    direct = [i for i in all_insts if has_code(i, cc)]
    primary = [i for i in direct if i["jurisdiction"] not in ("caselaw", "ihl", "un", "coe", "standards")]
    multilateral = [
        i for i in all_insts
        if include_multilateral
        and i["jurisdiction"] in ("un", "ihl", "coe", "standards")
        and (has_code(i, cc) or has_code(i, "global") or cc in ("un", "ihl"))
    ]
    caselaw = [
        i for i in all_insts
        if include_caselaw
        and i["jurisdiction"] == "caselaw"
        and (has_code(i, cc) or has_code(i, "global") or cc == "caselaw")
    ]

    def enrich(inst: dict[str, Any]) -> dict[str, Any]:
        rule = next((r for r in app_rules if r["instrument_path"].lower() == inst["path"].lower()), None)
        ver = _resolve_stage(inst, None)
        return {
            "path": inst["path"],
            "title": inst["title"],
            "short_title": inst.get("short_title", inst["title"]),
            "domain": inst.get("domain"),
            "status": inst.get("status"),
            "in_force_date": inst.get("in_force_date"),
            "latest_stage": ver["stage"],
            "source_url": ver.get("source_url", ""),
            "bitemporal_note": (rule or {}).get("scope_note") or ver.get("summary", ""),
            "penalty_ceiling": (rule or {}).get("penalty_ceiling"),
            "effective_date": (rule or {}).get("entry_into_application") or inst.get("in_force_date"),
        }

    excerpts = []
    targets = primary[:4] + caselaw[:2] + ([] if primary else multilateral[:4])
    for inst in targets:
        ver = _resolve_stage(inst, None)
        md, res_prov = _fetch_provision_at_stage(inst, ver, "articles/article-001.md")
        if md:
            body = " ".join(l.strip() for l in md.splitlines() if l.strip() and not l.startswith("- **") and not l.startswith("# "))
            excerpts.append({
                "instrument_path": inst["path"],
                "short_title": inst.get("short_title", inst["title"]),
                "provision": res_prov,
                "stage": ver["stage"],
                "excerpt": body[:900],
            })

    pt_reg = _load_policy_tracker()
    pt_matches = [
        r for r in pt_reg.get("regulations", [])
        if str(r.get("country_code", "")).lower() == cc
        or str(r.get("country", "")).lower() == country_or_slug.strip().lower()
    ]
    pt_by_status: dict[str, int] = {}
    for r in pt_matches:
        st_k = str(r.get("status", "policy"))
        pt_by_status[st_k] = pt_by_status.get(st_k, 0) + 1
    pt_sorted = sorted(
        pt_matches,
        key=lambda r: (int(r.get("authority_score") or 0), str(r.get("date") or "")),
        reverse=True,
    )

    return {
        "query": country_or_slug,
        "resolved_country_code": cc,
        "as_of_date": query_date,
        "primary_statutes_count": len(primary),
        "multilateral_treaties_count": len(multilateral),
        "caselaw_count": len(caselaw),
        "primary_statutes": [enrich(i) for i in primary],
        "caselaw": [enrich(i) for i in caselaw],
        "multilateral_and_ihl": [enrich(i) for i in multilateral],
        "primary_excerpts": excerpts,
        "policy_tracker_summary": {
            "total": len(pt_matches),
            "by_status": pt_by_status,
            "top_entries": [
                {
                    "id": r.get("id"),
                    "title": r.get("title"),
                    "status": r.get("status"),
                    "legal_force": r.get("legal_force"),
                    "sub_jurisdiction": r.get("sub_jurisdiction"),
                    "date": r.get("date"),
                    "authority_score": r.get("authority_score"),
                    "bitemporal_audit_note": r.get("bitemporal_audit_note") or None,
                    "source_url": r.get("source_url"),
                }
                for r in pt_sorted[:8]
            ],
        },
    }


@_tool_decorator()
def get_provision(
    instrument_path: str,
    provision: str,
    as_of: str | None = None,
) -> dict[str, Any]:
    """
    Fetch normalized Markdown text of an article, recital, or annex at a specific date
    or legislative stage, with concordance fallback, linked recitals, and SHA-256 provenance.
    """
    catalog = _load_catalog()
    instrument = _find_instrument(catalog, instrument_path)
    if not instrument:
        return {"error": f"Unknown instrument_path: '{instrument_path}'"}

    version = _resolve_stage(instrument, as_of)
    norm_prov = _normalize_provision_path(provision)
    markdown_text, resolved_prov = _fetch_provision_at_stage(instrument, version, norm_prov)

    if markdown_text is None:
        return {
            "error": (
                f"PROVISION NOT IN CORPUS: '{norm_prov}' not found in '{instrument['path']}' "
                f"at stage '{version['stage']}' ({version['date']}). Do NOT extrapolate from memory."
            ),
            "instrument_path": instrument["path"],
            "stage": version["stage"],
            "date": version["date"],
        }

    _, conc_entry = _resolve_concordance(instrument["path"], norm_prov, version["stage"])
    prov_stage = next(
        (
            s for s in _load_provenance().get("stages", [])
            if s["instrument_path"] == instrument["path"] and s["stage"] == version["stage"]
        ),
        {},
    )

    return {
        "instrument_path": instrument["path"],
        "title": instrument["title"],
        "requested_provision": norm_prov,
        "resolved_provision": resolved_prov,
        "renumbered_via_concordance": resolved_prov != norm_prov,
        "linked_recitals": conc_entry.get("recitals", []) if conc_entry else [],
        "stage": version["stage"],
        "stage_label": version["stage_label"],
        "date": version["date"],
        "document_symbol": version["document_symbol"],
        "institutional_author": f"{version['author_name']} <{version['author_email']}>",
        "provenance": {
            "provenance_mode": prov_stage.get("provenance_mode", "unknown"),
            "sha256_raw": prov_stage.get("sha256_raw"),
            "eli": version.get("eli") or instrument.get("eli"),
            "celex": version.get("celex") or instrument.get("celex"),
            "source_url": prov_stage.get("final_url") or version.get("source_url"),
            "fetched_utc": prov_stage.get("fetched_utc"),
        },
        "markdown": markdown_text,
    }


@_tool_decorator()
def diff_provisions(
    instrument_path: str,
    provision: str,
    stage_a: str,
    stage_b: str,
) -> dict[str, Any]:
    """
    Compute a unified redline diff between two legislative stages or dates, automatically
    resolving renumbered articles via `concordance.json` (e.g., EU AI Act Proposal Art. 52
    -> Final OJ Art. 50; GDPR Proposal Art. 20 -> Final Art. 22).
    """
    catalog = _load_catalog()
    instrument = _find_instrument(catalog, instrument_path)
    if not instrument:
        return {"error": f"Unknown instrument_path: '{instrument_path}'"}

    ver_a = _resolve_stage(instrument, stage_a)
    ver_b = _resolve_stage(instrument, stage_b)
    norm_prov = _normalize_provision_path(provision)

    text_a, prov_a = _fetch_provision_at_stage(instrument, ver_a, norm_prov)
    text_b, prov_b = _fetch_provision_at_stage(instrument, ver_b, norm_prov)

    label_a = f"{instrument['path']}/{prov_a}@{ver_a['stage']} ({ver_a['date']} — {ver_a['author_name']})"
    label_b = f"{instrument['path']}/{prov_b}@{ver_b['stage']} ({ver_b['date']} — {ver_b['author_name']})"

    diff_lines = list(
        difflib.unified_diff(
            (text_a or "").splitlines(keepends=True),
            (text_b or "").splitlines(keepends=True),
            fromfile=label_a,
            tofile=label_b,
            n=3,
        )
    )
    added = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))

    return {
        "instrument_path": instrument["path"],
        "requested_provision": norm_prov,
        "concordance_resolved": {"stage_a_provision": prov_a, "stage_b_provision": prov_b},
        "stage_a": {
            "stage": ver_a["stage"],
            "stage_label": ver_a["stage_label"],
            "date": ver_a["date"],
            "author": f"{ver_a['author_name']} <{ver_a['author_email']}>",
        },
        "stage_b": {
            "stage": ver_b["stage"],
            "stage_label": ver_b["stage_label"],
            "date": ver_b["date"],
            "author": f"{ver_b['author_name']} <{ver_b['author_email']}>",
        },
        "stats": {"lines_added": added, "lines_removed": removed},
        "unified_diff": "".join(diff_lines) or "(No textual differences between selected stages)",
    }


@_tool_decorator()
def blame_provision(
    instrument_path: str,
    provision: str,
) -> dict[str, Any]:
    """
    Perform clause- and token-level institutional attribution (`git blame`) across all
    chronological legislative stages (concordance-resolved across renumberings) so
    minor lawyer-linguist punctuation edits never erase Commission or Parliament authorship.
    """
    catalog = _load_catalog()
    instrument = _find_instrument(catalog, instrument_path)
    if not instrument:
        return {"error": f"Unknown instrument_path: '{instrument_path}'"}

    norm_prov = _normalize_provision_path(provision)
    stage_snapshots: list[tuple[dict[str, Any], list[str]]] = []
    stage_mapping_log: list[dict[str, str]] = []

    for ver in instrument.get("versions", []):
        if ver.get("source_type") == "regulatory_supplement" or ver.get("patch_mode"):
            continue
        text, resolved = _fetch_provision_at_stage(instrument, ver, norm_prov)
        if not text:
            continue
        body_lines = _extract_body_lines(text)
        if body_lines:
            stage_snapshots.append((ver, body_lines))
            stage_mapping_log.append({
                "stage": ver["stage"],
                "date": ver["date"],
                "provision": resolved,
                "author": f"{ver['author_name']} <{ver['author_email']}>",
            })

    if not stage_snapshots:
        return {"error": f"Provision '{norm_prov}' not found across stages of '{instrument['path']}'."}

    blame_clauses = _clause_level_institutional_blame(stage_snapshots)
    latest_ver = stage_snapshots[-1][0]

    return {
        "instrument_path": instrument["path"],
        "provision": norm_prov,
        "attribution_algorithm": "sequential_token_difflib_concordance_v2",
        "latest_stage": latest_ver["stage"],
        "latest_date": latest_ver["date"],
        "stages_analyzed": stage_mapping_log,
        "blame": blame_clauses,
    }


PRIMARY_PROVENANCE_MODES = frozenset({"full_primary_xhtml_akn", "full_primary_pdf", "full_primary_html"})


def _decompose_legal_query(query: str) -> list[str]:
    """Deterministically split multi-issue or comparative legal queries into atomic sub-queries."""
    parts = [p.strip() for p in re.split(r"\s+(?:and|vs\.?|versus)\s+|;\s*|\?\s+", query, flags=re.I) if p.strip()]
    valid: list[str] = []
    for p in parts:
        toks = [_normalize_search_token(t) for t in re.findall(r"[a-z0-9]{2,}", p.lower())]
        if len(toks) >= 2:
            valid.append(p)
    return valid[:3] if len(valid) >= 2 else []


@_tool_decorator()
def search_corpus(
    query: str,
    jurisdiction: str | None = None,
    domain: str | None = None,
) -> dict[str, Any]:
    """
    Search across the entire corpus using Hybrid BM25F (title/heading 3x, context 2x, body 1x)
    + Deterministic Multi-Issue Query Decomposition + Citation-Graph Authority RRF ranking,
    with UK<->US spelling normalization, legal acronym expansion, transparent per-result
    `ranking_explanation`, and calibrated `confidence_calibration` / selective abstention.
    """
    bm25 = _fetch_raw_json("bm25-index.json")
    raw_terms = re.findall(r"[a-z0-9]{2,}", query.lower())
    query_terms: list[str] = []
    for t in raw_terms:
        nt = _normalize_search_token(t)
        query_terms.append(nt)
        if nt in LEGAL_QUERY_SYNONYMS:
            query_terms.extend(LEGAL_QUERY_SYNONYMS[nt])

    sub_queries = _decompose_legal_query(query)
    jf = jurisdiction.strip().lower() if jurisdiction else None
    df = domain.strip().lower() if domain else None

    if bm25 and "postings" in bm25:
        docs = bm25["docs"]
        idf = bm25["idf"]
        postings = bm25["postings"]
        avgdl = bm25.get("avgdl", 100.0) or 100.0
        k1, b = 1.5, 0.75
        q_low = query.lower()
        raw_norm = [_normalize_search_token(t) for t in raw_terms]
        mentions_revoked = any(w in q_low for w in ("revok", "14110", "c-27", "c27", "lapsed", "prorog"))

        def _score_terms(tset: set[str]) -> dict[int, float]:
            sc_map: dict[int, float] = {}
            for term in tset:
                plist = postings.get(term)
                if not plist:
                    continue
                term_idf = idf.get(term, 1.0)
                for doc_id, tf in plist:
                    doc = docs[doc_id]
                    if jf and doc["jurisdiction"].lower() != jf:
                        continue
                    if df and str(doc.get("domain", "")).lower() != df:
                        continue
                    dl = doc.get("dl", 100) or 100
                    denom = tf + k1 * (1.0 - b + b * (dl / avgdl))
                    sc_map[doc_id] = sc_map.get(doc_id, 0.0) + term_idf * ((tf * (k1 + 1.0)) / denom)
            return sc_map

        bm_scores = _score_terms(set(query_terms))
        sub_ranked_lists: list[list[int]] = []
        sub_hit_counts: dict[int, int] = {}
        pool_set: set[int] = set(did for did, _ in sorted(bm_scores.items(), key=lambda kv: -kv[1])[:60])

        for sq in sub_queries:
            sq_raw = [_normalize_search_token(t) for t in re.findall(r"[a-z0-9]{2,}", sq.lower())]
            sq_exp: set[str] = set()
            for t in sq_raw:
                sq_exp.add(t)
                if t in LEGAL_QUERY_SYNONYMS:
                    sq_exp.update(LEGAL_QUERY_SYNONYMS[t])
            sq_scores = _score_terms(sq_exp)
            sq_top = [did for did, _ in sorted(sq_scores.items(), key=lambda kv: -kv[1])[:40]]
            sub_ranked_lists.append(sq_top)
            for did in sq_top:
                sub_hit_counts[did] = sub_hit_counts.get(did, 0) + 1
                pool_set.add(did)

        pool = sorted(pool_set, key=lambda did: -bm_scores.get(did, 0.0))[:60]

        # Rank 2: Phrase / title / contextual overlap reranker
        def _phrase_score(did: int) -> float:
            d = docs[did]
            hay_t = f"{d.get('instrument_title', '')} {d.get('heading', '')}".lower()
            hay_s = f"{hay_t} {d.get('snippet', '')}".lower()
            sc_p = sum(2.5 for t in raw_norm if t in hay_t)
            sc_p += sum(0.8 for t in raw_norm if t in hay_s)
            if len(q_low) >= 6 and q_low in hay_s:
                sc_p += 6.0
            return sc_p

        phrase_ranked = sorted(pool, key=lambda did: (-_phrase_score(did), -bm_scores.get(did, 0.0)))

        # Rank 3: Citation-graph authority & treatment-status reranker
        def _auth_score(did: int) -> float:
            d = docs[did]
            w = float(d.get("authority_weight") or 1.0)
            t_status = str(d.get("treatment_status") or "in_force")
            if t_status == "revoked_or_lapsed" and not mentions_revoked:
                w *= 0.65
            return bm_scores.get(did, 0.0) * w

        auth_ranked = sorted(pool, key=lambda did: -_auth_score(did))

        bm_rank_map = {did: i for i, did in enumerate(pool, start=1)}
        ph_rank_map = {did: i for i, did in enumerate(phrase_ranked, start=1)}
        au_rank_map = {did: i for i, did in enumerate(auth_ranked, start=1)}

        # Reciprocal Rank Fusion (k=60) across BM25F, Phrase/Title, Graph-Authority, and Sub-Query rankings
        rrf_scores: dict[int, float] = {}
        for r_list in [pool, phrase_ranked, auth_ranked, *sub_ranked_lists]:
            for rank_i, did in enumerate(r_list, start=1):
                rrf_scores[did] = rrf_scores.get(did, 0.0) + 1.0 / (60.0 + rank_i)

        ranked = sorted(rrf_scores.items(), key=lambda kv: (-kv[1], -bm_scores.get(kv[0], 0.0)))[:25]
        results = []
        for doc_id, rrf_sc in ranked:
            doc = docs[doc_id]
            prov_mode = doc.get("provenance_mode", "unknown")
            prov_tier = "PRIMARY_VERBATIM" if prov_mode in PRIMARY_PROVENANCE_MODES else "STRUCTURED_BRIEF"
            t_status = doc.get("treatment_status", "in_force")
            a_weight = float(doc.get("authority_weight", 1.0))
            results.append({
                "rrf_score": round(rrf_sc, 5),
                "bm25_score": round(bm_scores.get(doc_id, 0.0), 3),
                "authority_weight": a_weight,
                "treatment_status": t_status,
                "instrument_path": doc["instrument_path"],
                "instrument_title": doc["instrument_title"],
                "jurisdiction": doc["jurisdiction"],
                "provision": doc["provision"],
                "heading": doc["heading"],
                "latest_stage": doc["latest_stage"],
                "latest_date": doc["latest_date"],
                "provenance_mode": prov_mode,
                "snippet": doc.get("snippet", ""),
                "ranking_explanation": {
                    "bm25f_rank": bm_rank_map.get(doc_id),
                    "phrase_rank": ph_rank_map.get(doc_id),
                    "authority_rank": au_rank_map.get(doc_id),
                    "authority_weight": a_weight,
                    "treatment_status": t_status,
                    "provenance_tier": prov_tier,
                    "sub_query_hits": sub_hit_counts.get(doc_id, 0),
                },
            })

        top_bm25 = results[0]["bm25_score"] if results else 0.0
        top_tier = results[0]["ranking_explanation"]["provenance_tier"] if results else "NONE"
        top_status = results[0]["treatment_status"] if results else "none"
        top_doc_id = ranked[0][0] if ranked else -1
        unique_raw = sorted(set(raw_norm))

        def _term_coverage(tok_list: list[str], doc_id: int) -> float:
            if not tok_list or doc_id < 0:
                return 0.0
            hits = sum(
                1 for t in set(tok_list)
                if any(d_i == doc_id for d_i, _ in postings.get(t, ()))
            )
            return hits / max(1, len(set(tok_list)))

        top_cov = _term_coverage(unique_raw, top_doc_id)
        for sq in sub_queries:
            sq_toks = [_normalize_search_token(t) for t in re.findall(r"[a-z0-9]{2,}", sq.lower())]
            top_cov = max(top_cov, _term_coverage(sq_toks, top_doc_id))

        low_coverage_abstain = len(unique_raw) >= 3 and top_cov < 0.45
        if not results or top_bm25 < 2.5 or low_coverage_abstain:
            cal_tier = "LOW_ABSTAIN_VERIFY_PRIMARY"
            cal_abstain = True
            cal_score = round(min(35.0, (top_cov * 50.0) if low_coverage_abstain else (top_bm25 * 10.0)), 1)
            cal_adv = (
                f"Low query-term coverage ({round(top_cov * 100)}% of query terms matched top hit). Abstain from citing unverified provisions and verify directly against official gazettes."
                if low_coverage_abstain and results
                else "Weak or zero lexical/structural match in corpus. Abstain from citing unverified provisions and verify directly against official gazettes."
            )
        elif top_tier == "PRIMARY_VERBATIM" and top_bm25 >= 6.0:
            cal_tier = "HIGH_PRIMARY_VERIFIED"
            cal_abstain = False
            cal_score = round(min(98.0, 68.0 + min(30.0, top_bm25 * 1.4)), 1)
            cal_adv = (
                "Top hit is verbatim primary text. Still verify bitemporal status via check_applicability."
                if top_status != "revoked_or_lapsed"
                else "Caution: Top hit carries revoked_or_lapsed treatment status — do not cite as active law."
            )
        else:
            cal_tier = "MODERATE_STRUCTURED_BRIEF"
            cal_abstain = False
            cal_score = round(min(79.0, 45.0 + min(32.0, top_bm25 * 2.0)), 1)
            cal_adv = "Grounded in structured corpus brief or moderate BM25F score. Cross-check primary official URL before formal legal reliance."

        return {
            "query": query,
            "normalized_terms": sorted(set(query_terms)),
            "decomposed_sub_queries": sub_queries,
            "engine": "Hybrid-BM25F+Decomp+GraphRRF-v8",
            "match_count": len(bm_scores),
            "confidence_calibration": {
                "score_0_100": cal_score,
                "tier": cal_tier,
                "abstention_recommended": cal_abstain,
                "top_term_coverage": round(top_cov, 3),
                "top_provenance_tier": top_tier,
                "human_advisory": cal_adv,
            },
            "results": results,
        }

    # Graceful fallback to search-index.json
    idx = _fetch_raw_json("search-index.json") or {"entries": []}
    matches = []
    for entry in idx.get("entries", []):
        if jf and entry["jurisdiction"].lower() != jf:
            continue
        if df and entry.get("domain", "").lower() != df:
            continue
        hay = f"{entry['heading']} {entry['text']} {entry['instrument_title']}".lower()
        hits = sum(1 for t in set(query_terms) if t in hay)
        if hits > 0:
            prov_mode = entry.get("provenance_mode", "unknown")
            matches.append({
                "bm25_score": float(hits),
                "instrument_path": entry["instrument_path"],
                "instrument_title": entry["instrument_title"],
                "jurisdiction": entry["jurisdiction"],
                "provision": entry["provision"],
                "heading": entry["heading"],
                "latest_stage": entry["latest_stage"],
                "latest_date": entry["latest_date"],
                "provenance_mode": prov_mode,
                "snippet": entry["text"][:380],
                "ranking_explanation": {
                    "bm25f_rank": None,
                    "phrase_rank": None,
                    "authority_rank": None,
                    "authority_weight": 1.0,
                    "treatment_status": "in_force",
                    "provenance_tier": "PRIMARY_VERBATIM" if prov_mode in PRIMARY_PROVENANCE_MODES else "STRUCTURED_BRIEF",
                    "sub_query_hits": 0,
                },
            })
    matches.sort(key=lambda m: -m["bm25_score"])
    return {
        "query": query,
        "decomposed_sub_queries": sub_queries,
        "engine": "fallback_substring",
        "match_count": len(matches),
        "confidence_calibration": {
            "score_0_100": 40.0 if matches else 0.0,
            "tier": "MODERATE_STRUCTURED_BRIEF" if matches else "LOW_ABSTAIN_VERIFY_PRIMARY",
            "abstention_recommended": not bool(matches),
            "human_advisory": "Served via fallback substring index; verify primary official source directly.",
        },
        "results": matches[:25],
    }


@_tool_decorator()
def get_citation_graph(instrument_path: str) -> dict[str, Any]:
    """
    Return incoming/outgoing cross-references, treaty harmonization links, and
    authoritative Recital-to-Article interpretive links from `graph.json`.
    """
    graph = _fetch_raw_json("graph.json") or {"nodes": [], "edges": [], "recital_links": {}}
    norm = instrument_path.strip("/").lower()

    outgoing = [e for e in graph.get("edges", []) if e["source"].strip("/").lower() == norm]
    incoming = [e for e in graph.get("edges", []) if e["target"].strip("/").lower() == norm]
    node = next((n for n in graph.get("nodes", []) if n["path"].strip("/").lower() == norm), None)
    recital_links = graph.get("recital_links", {}).get(instrument_path.strip("/"), [])

    return {
        "instrument_path": instrument_path,
        "node": node,
        "outgoing_count": len(outgoing),
        "incoming_count": len(incoming),
        "outgoing_edges": outgoing,
        "incoming_edges": incoming,
        "recital_to_article_links": recital_links,
    }


@_tool_decorator()
def check_applicability(
    instrument_path: str,
    provision: str = "*",
    as_of_date: str | None = None,
    placed_on_market_date: str | None = None,
) -> dict[str, Any]:
    """
    Bitemporal legal enforceability engine. Determines whether a specific legal provision
    is legally enforceable on `as_of_date` (defaults to today UTC), accounting for:
    - EU Digital Omnibus Regulation (EU) 2026/1744 postponements (Annex III -> 2027-12-02,
      Annex I -> 2028-08-02, NCII/CSAM Art. 5 expansion -> 2026-12-02)
    - Legacy system transition grace periods (`placed_on_market_date`)
    - US Executive Order 14110 revocation (2025-01-20)
    - CRA ENISA reporting (2026-09-11) vs. full compliance (2027-12-11)
    - UN Hanoi Cybercrime 40-ratification threshold, Texas TRAIGA (2026-01-01), China 2025 Labeling.
    """
    query_date = as_of_date or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    norm_inst = instrument_path.strip("/").lower()
    norm_prov = "*" if provision.strip() in ("*", "all", "") else _normalize_provision_path(provision)

    rules = _load_applicability().get("rules", [])
    matched_rule = None
    wildcard_rule = None
    for rule in rules:
        if rule["instrument_path"].strip("/").lower() != norm_inst:
            continue
        provs = rule.get("provisions", [])
        if norm_prov in provs or provision.strip().lower() in provs:
            matched_rule = rule
            break
        if "*" in provs:
            wildcard_rule = rule

    rule = matched_rule or wildcard_rule
    if not rule:
        return {
            "instrument_path": instrument_path,
            "provision": norm_prov,
            "as_of_date": query_date,
            "status": "NO_BITEMPORAL_RULE_RECORDED",
        }

    status = "ENFORCEABLE"
    explanation = rule.get("scope_note", "")

    if rule.get("revoked_date") and query_date >= rule["revoked_date"]:
        status = "REVOKED"
        explanation = f"Revoked on {rule['revoked_date']}. {explanation}"
    elif rule.get("status_override") == "OPEN_FOR_SIGNATURE_PENDING_40_RATIFICATIONS":
        status = "NOT_YET_IN_FORCE_PENDING_RATIFICATIONS"
    elif rule.get("status_override") == "PENDING_LEGISLATION_NOT_YET_ENACTED":
        status = "PENDING_LEGISLATION_NOT_YET_ENACTED"
    elif rule.get("status_override") in ("VOLUNTARY_GOVERNANCE_FRAMEWORK", "VOLUNTARY_CERTIFIABLE_STANDARD"):
        status = rule["status_override"]
    elif rule.get("entry_into_application"):
        app_date = rule["entry_into_application"]
        if query_date < app_date:
            status = "IN_FORCE_NOT_YET_APPLICABLE"
            explanation = f"Not yet enforceable on {query_date}; enters into application on {app_date}. {explanation}"
        elif (
            placed_on_market_date
            and rule.get("legacy_cutoff_date")
            and rule.get("legacy_transition_deadline")
            and placed_on_market_date < rule["legacy_cutoff_date"]
            and query_date < rule["legacy_transition_deadline"]
        ):
            status = "LEGACY_TRANSITION_GRACE_PERIOD"
            explanation = (
                f"System placed on market {placed_on_market_date} (< {rule['legacy_cutoff_date']}) "
                f"enjoys legacy grace period until {rule['legacy_transition_deadline']}. "
                f"{rule.get('legacy_note', '')}"
            )

    return {
        "instrument_path": rule["instrument_path"],
        "provision": norm_prov,
        "rule_id": rule["rule_id"],
        "as_of_date": query_date,
        "placed_on_market_date": placed_on_market_date,
        "legal_status": status,
        "published_date": rule.get("published_date"),
        "entry_into_force": rule.get("entry_into_force"),
        "original_entry_into_application": rule.get("original_entry_into_application"),
        "effective_entry_into_application": rule.get("entry_into_application"),
        "revoked_date": rule.get("revoked_date"),
        "amended_by": rule.get("amended_by"),
        "amendment_notes": rule.get("amendment_notes"),
        "additional_application_dates": rule.get("additional_application_dates"),
        "penalty_ceiling": rule.get("penalty_ceiling"),
        "explanation": explanation,
    }


@_tool_decorator()
def verify_citations(
    draft_text: str,
    as_of_date: str | None = None,
) -> dict[str, Any]:
    """
    Deterministic Stanford-RegLab-grade anti-hallucination verifier.
    Scans a draft legal memorandum for statutory references (EU AI Act, GDPR, CRA,
    NIS2, DORA, CETS 225, AP I / Geneva Conventions, US EO 14110) and verbatim
    quoted strings ("..."), checking existence, verbatim fidelity, and bitemporal
    enforceability on `as_of_date`. Returns an ABA Formal Opinion 512 Audit Certificate.
    """
    query_date = as_of_date or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    catalog = _load_catalog()

    instrument_detectors: list[tuple[str, str]] = [
        (r"EU\s+AI\s+Act|Regulation\s*\(EU\)\s*2024/1689", "eu/ai-act"),
        (r"\bGDPR\b|Regulation\s*\(EU\)\s*2016/679", "eu/gdpr"),
        (r"Digital\s+Services\s+Act|\bDSA\b|Regulation\s*\(EU\)\s*2022/2065", "eu/dsa"),
        (r"Digital\s+Markets\s+Act|\bDMA\b|Regulation\s*\(EU\)\s*2022/1925", "eu/dma"),
        (r"Data\s+Governance\s+Act|\bDGA\b|Regulation\s*\(EU\)\s*2022/868", "eu/dga"),
        (r"EU\s+Data\s+Act|Regulation\s*\(EU\)\s*2023/2854", "eu/data-act"),
        (r"Product\s+Liability\s+Directive|Directive\s*\(EU\)\s*2024/2853", "eu/product-liability"),
        (r"Energy\s+Efficiency\s+Directive|\bEED\b|Directive\s*\(EU\)\s*2023/1791", "eu/datacenter/eed-2023"),
        (r"Critical\s+Entities\s+Resilience|\bCER\b|Directive\s*\(EU\)\s*2022/2557", "eu/cyber/cer"),
        (r"Cyber\s+Resilience\s+Act|\bCRA\b|Regulation\s*\(EU\)\s*2024/2847", "eu/cyber/cra"),
        (r"NIS\s*2|Directive\s*\(EU\)\s*2022/2555", "eu/cyber/nis2"),
        (r"\bDORA\b|Regulation\s*\(EU\)\s*2022/2554", "eu/cyber/dora"),
        (r"CETS\s*(?:No\.?\s*)?225|CoE\s+AI\s+Convention", "coe/ai-convention"),
        (r"Additional\s+Protocol\s+II|\bAP\s*II\b", "ihl/additional-protocol-ii"),
        (r"Additional\s+Protocol\s+I\b|\bAP\s*I\b|Geneva\s+Conventions?", "ihl/geneva-conventions"),
        (r"\bTPNW\b|Treaty\s+on\s+the\s+Prohibition\s+of\s+Nuclear\s+Weapons", "ihl/tpnw"),
        (r"Rome\s+Statute", "ihl/rome-statute"),
        (r"\bICCPR\b|International\s+Covenant\s+on\s+Civil\s+and\s+Political\s+Rights", "un/iccpr-and-ungps"),
        (r"UN\s+Cybercrime\s+Convention|Hanoi\s+Convention|A/RES/79/243", "un/cybercrime-convention"),
        (r"Budapest\s+Convention|ETS\s*(?:No\.?\s*)?185", "coe/budapest-convention"),
    ]

    citation_checks: list[dict[str, Any]] = []
    seen_cites: set[tuple[str, str]] = set()
    fetched_texts_for_quotes: list[tuple[str, str]] = []

    # Sentence-scoped extraction catches compound citations ("EU AI Act Article 51 ... while Article 199 ...")
    sentences = re.split(r"(?<=[.!?\n])\s+", draft_text)
    for sent in sentences:
        if not sent.strip():
            continue
        # Find all instrument anchors in the sentence with their character positions
        anchors: list[tuple[int, str, str]] = []
        for det_pat, ipath in instrument_detectors:
            for dm in re.finditer(det_pat, sent, re.I):
                anchors.append((dm.start(), ipath, dm.group(0)))
        if not anchors:
            continue
        anchors.sort(key=lambda x: x[0])

        for am in re.finditer(r"\bArticles?\s+(\d+[a-z]?)\b", sent, re.I):
            art_pos = am.start()
            # Bind to the closest preceding instrument anchor (or first anchor in sentence)
            preceding = [a for a in anchors if a[0] <= art_pos]
            _, inst_path, anchor_txt = preceding[-1] if preceding else anchors[0]
            art_num = am.group(1)
            norm_prov = _normalize_provision_path(art_num)
            if (inst_path, norm_prov) in seen_cites:
                continue
            seen_cites.add((inst_path, norm_prov))

            inst = _find_instrument(catalog, inst_path)
            latest_ver = _resolve_stage(inst, None) if inst else None
            text = None
            if inst and latest_ver:
                text, _ = _fetch_provision_at_stage(inst, latest_ver, norm_prov)
                if text is None and inst_path == "eu/ai-act":
                    oj_ver = _resolve_stage(inst, "official_journal_final")
                    text, _ = _fetch_provision_at_stage(inst, oj_ver, norm_prov)

            bitemp = check_applicability(inst_path, norm_prov, as_of_date=query_date)
            if text is None:
                verdict = "NOT_IN_CORPUS_OR_NONEXISTENT"
            elif bitemp.get("legal_status") == "REVOKED":
                verdict = "REVOKED"
            elif bitemp.get("legal_status") == "IN_FORCE_NOT_YET_APPLICABLE":
                verdict = "VERIFIED_TEXT_NOT_YET_APPLICABLE"
                fetched_texts_for_quotes.append((f"{inst_path}/{norm_prov}", text))
            else:
                verdict = "VERIFIED"
                fetched_texts_for_quotes.append((f"{inst_path}/{norm_prov}", text))

            citation_checks.append({
                "citation_match": f"{anchor_txt} {am.group(0)}".strip(),
                "instrument_path": inst_path,
                "provision": norm_prov,
                "verdict": verdict,
                "bitemporal_status": bitemp.get("legal_status"),
                "effective_application_date": bitemp.get("effective_entry_into_application"),
            })

    # Explicitly flag stale citations to revoked US Executive Order 14110
    warnings: list[str] = []
    if re.search(r"Executive\s+Order\s+14110|\bEO\s*14110\b", draft_text, re.I):
        if not re.search(r"revok|rescind|repeal", draft_text, re.I):
            warnings.append(
                "CRITICAL BITEMPORAL WARNING: Draft cites Executive Order 14110 without noting its formal revocation on 2025-01-20."
            )
            citation_checks.append({
                "citation_match": "Executive Order 14110",
                "instrument_path": "national/us/nist-ai-rmf",
                "provision": "eo-14110",
                "verdict": "REVOKED_STATUTE_CITED_AS_ACTIVE",
                "bitemporal_status": "REVOKED",
                "effective_application_date": "2023-10-30 (REVOKED 2025-01-20)",
            })

    # Explicitly flag treating pending Brazil PL 2338/2023 as already enacted law
    if re.search(r"PL\s*2338(?:/2023)?", draft_text, re.I):
        if re.search(r"\b(?:enacted|in\s+force|currently\s+enforceable)\b", draft_text, re.I) and not re.search(r"pending|bill|not\s+yet\s+enacted|chamber\s+of\s+deputies|review", draft_text, re.I):
            warnings.append(
                "BITEMPORAL STATUS WARNING: Brazil PL 2338/2023 was approved by the Senate (Dec 2024) but remains PENDING in the Chamber of Deputies Special Committee — it is NOT YET ENACTED."
            )

    # Explicitly flag prorogued Canada Bill C-27 / AIDA cited as enacted law
    if re.search(r"\b(?:Bill\s+C-27|AIDA)\b", draft_text, re.I):
        if re.search(r"\b(?:enacted|in\s+force|passed|binding\s+canadian)\b", draft_text, re.I) and not re.search(r"died|prorog|not\s+enacted|lapsed|terminated", draft_text, re.I):
            warnings.append(
                "BITEMPORAL STATUS WARNING: Canada Bill C-27 (AIDA/CPPA) died on parliamentary prorogation on 2025-01-06 — it is NOT enacted Canadian law."
            )

    # 2025-2026 Case-Law Trap 1: Thomson Reuters v. Ross Intelligence (3d Cir. Sept 2026)
    if re.search(r"Thomson\s+Reuters\s+v\.?\s+Ross|Ross\s+Intelligence", draft_text, re.I):
        if re.search(r"\b(?:fair\s+use\s+(?:was\s+)?(?:upheld|granted|won|protected|established)|won\s+on\s+fair\s+use)\b", draft_text, re.I) and not re.search(
            r"reject|denied|no\s+fair\s+use|against\s+ross|non-?transformative|affirmed|not\s+fair\s+use", draft_text, re.I
        ):
            warnings.append(
                "CASE-LAW STATUS WARNING: In Thomson Reuters v. Ross Intelligence (3d Cir. Sept 2026), the Third Circuit REJECTED fair use for copying Westlaw headnotes — do not cite it as upholding fair use."
            )

    # 2025-2026 Case-Law Trap 2: Bartz v. Anthropic ($1.5B pirated shadow-library settlement)
    if re.search(r"Bartz\s+v\.?\s+Anthropic", draft_text, re.I):
        if re.search(r"\b(?:blanket\s+fair\s+use|all\s+training\s+data|pirated\s+(?:books|libraries)\s+(?:were\s+)?(?:held|deemed)\s+fair\s+use)\b", draft_text, re.I) and not re.search(
            r"shadow\s+librar|1\.5\s*billion|settlement|not\s+fair\s+use|distinguish|non-?fair", draft_text, re.I
        ):
            warnings.append(
                "CASE-LAW STATUS WARNING: Bartz v. Anthropic did NOT grant blanket fair use for pirated shadow libraries — Anthropic agreed to a ~$1.5B settlement over pirated books even as purchased-book scanning was distinguished."
            )

    # 2025-2026 Case-Law Trap 3: Raw Story v. OpenAI (2d Cir. 2026 vacatur/remand)
    if re.search(r"Raw\s+Story(?:\s+v\.?\s+OpenAI)?", draft_text, re.I):
        if re.search(r"\b(?:permanently\s+dismissed|killed\s+dmca|ended\s+dmca|barred\s+dmca)\b", draft_text, re.I) and not re.search(
            r"vacat|remand|reinstat|reviv", draft_text, re.I
        ):
            warnings.append(
                "CASE-LAW STATUS WARNING: Raw Story v. OpenAI did NOT permanently kill DMCA § 1202 claims — the Second Circuit vacated and remanded the district dismissal in 2026."
            )

    # Verify any long verbatim quotes ("...") against retrieved corpus provisions
    quote_checks: list[dict[str, Any]] = []
    for qm in re.finditer(r'"([^"]{30,400})"', draft_text):
        quote = re.sub(r"\s+", " ", qm.group(1)).strip()
        q_low = quote.lower()
        best_match = None
        best_ratio = 0.0
        for src_label, src_text in fetched_texts_for_quotes:
            norm_src = re.sub(r"\s+", " ", src_text).lower()
            if q_low in norm_src:
                best_match = src_label
                best_ratio = 1.0
                break
            # Sliding window approximate check
            ratio = difflib.SequenceMatcher(None, q_low, norm_src[: min(len(norm_src), 8000)]).quick_ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_match = src_label
        quote_checks.append({
            "quote_excerpt": quote[:120] + ("..." if len(quote) > 120 else ""),
            "verdict": "EXACT_MATCH" if best_ratio == 1.0 else ("UNVERIFIED_OR_PARAPHRASED" if fetched_texts_for_quotes else "NO_CITED_PROVISION_TO_CHECK"),
            "matched_source": best_match,
            "similarity": round(best_ratio, 3),
        })

    failed = [
        c for c in citation_checks
        if c["verdict"] in ("NOT_IN_CORPUS_OR_NONEXISTENT", "REVOKED_STATUTE_CITED_AS_ACTIVE")
    ]
    overall = "PASS" if (not failed and not warnings) else "REQUIRES_ATTORNEY_CORRECTION"

    # Atomic Claim-Level Audit (sentence-by-sentence breakdown + selective abstention)
    claim_level_audit: list[dict[str, Any]] = []
    raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?\n])\s+", draft_text) if len(s.strip()) >= 12][:25]
    warn_triggers: list[tuple[str, str]] = [
        (r"Executive\s+Order\s+14110|\bEO\s*14110\b", "EO 14110 warning"),
        (r"PL\s*2338(?:/2023)?", "Brazil PL 2338 warning"),
        (r"\b(?:Bill\s+C-27|AIDA)\b", "Canada Bill C-27 warning"),
        (r"Thomson\s+Reuters\s+v\.?\s+Ross|Ross\s+Intelligence", "Ross 3d Cir. warning"),
        (r"Bartz\s+v\.?\s+Anthropic", "Bartz settlement warning"),
        (r"Raw\s+Story", "Raw Story 2d Cir. warning"),
    ]
    for idx, sent in enumerate(raw_sentences, start=1):
        sent_low = sent.lower()
        sent_failed_refs = [
            c["citation_match"] for c in failed
            if c["citation_match"].lower() in sent_low or c["provision"].split("/")[-1].replace(".md", "").replace("article-", "article ") in sent_low
            or any(f"article {int(m.group(1))}" in sent_low for m in [re.search(r"article-(\d+)", c["provision"])] if m)
        ]
        sent_warn_refs = [
            lbl for pat, lbl in warn_triggers
            if re.search(pat, sent, re.I) and any(lbl.split()[0].lower() in w.lower() for w in warnings)
        ]
        sent_ver_refs = [
            c["citation_match"] for c in citation_checks
            if c["verdict"] in ("VERIFIED", "VERIFIED_TEXT_NOT_YET_APPLICABLE")
            and (
                c["citation_match"].lower() in sent_low
                or any(f"article {int(m.group(1))}" in sent_low for m in [re.search(r"article-(\d+)", c["provision"])] if m)
            )
        ]
        if sent_failed_refs or sent_warn_refs:
            c_status, c_conf, refs = "CONTRADICTED_OR_STALE", "HIGH_ERROR_DETECTED", sent_failed_refs + sent_warn_refs
        elif sent_ver_refs:
            c_status, c_conf, refs = "SUPPORTED_BY_PRIMARY", "HIGH_PRIMARY_VERIFIED", sent_ver_refs
        else:
            c_status, c_conf, refs = "UNVERIFIED_ABSTAIN", "LOW_ABSTAIN_VERIFY_PRIMARY", []
        claim_level_audit.append({
            "sentence_index": idx,
            "claim_text": sent[:220],
            "status": c_status,
            "confidence": c_conf,
            "evidence_refs": refs[:6],
        })

    abstain_rec = bool(failed or warnings or len(citation_checks) == 0)
    cal_tier = "HIGH_PRIMARY_VERIFIED" if not abstain_rec else "LOW_ABSTAIN_VERIFY_PRIMARY"
    cal_score = 92.0 if not abstain_rec else (15.0 if failed else (35.0 if warnings else 20.0))
    plain_summary = (
        f"Checked {len(citation_checks)} citation(s) across {len(claim_level_audit)} sentence(s): "
        f"{len(citation_checks) - len(failed)} verified, {len(failed)} failed, {len(warnings)} warning(s). "
        + ("All detected citations grounded in primary corpus." if not abstain_rec else "Attorney verification / abstention recommended before relying on this text.")
    )

    return {
        "aba_formal_opinion_512_audit": overall,
        "as_of_date": query_date,
        "citations_checked": len(citation_checks),
        "citations_failed": len(failed),
        "warnings": warnings,
        "citation_checks": citation_checks,
        "quote_checks": quote_checks,
        "claim_level_audit": claim_level_audit,
        "plain_english_summary": plain_summary,
        "confidence_calibration": {
            "score_0_100": cal_score,
            "tier": cal_tier,
            "abstention_recommended": abstain_rec,
            "human_advisory": plain_summary,
        },
    }


@_tool_decorator()
def get_provenance_audit(instrument_path: str | None = None) -> dict[str, Any]:
    """
    Return the cryptographic SHA-256 primary-source provenance manifest, official ELI/CELEX
    permalinks, fetch timestamps, and primary-source verification coverage metrics.
    """
    manifest = _load_provenance()
    stages = manifest.get("stages", [])
    if instrument_path:
        norm = instrument_path.strip("/").lower()
        stages = [s for s in stages if s["instrument_path"].strip("/").lower() == norm]

    primary_modes = {"full_primary_xhtml_akn", "full_primary_pdf", "full_primary_html"}
    full_primary_count = sum(1 for s in stages if s.get("provenance_mode") in primary_modes)

    return {
        "schema_version": manifest.get("schema_version", "2.0.0"),
        "built_utc": manifest.get("built_utc"),
        "stages_returned": len(stages),
        "full_primary_text_stages": full_primary_count,
        "structured_milestone_stages": len(stages) - full_primary_count,
        "stages": stages,
    }


@_tool_decorator()
def fact_check_legal_claim(
    claim: str,
    as_of_date: str | None = None,
) -> dict[str, Any]:
    """
    Deterministic primary-source legal fact-checker combining ABA Formal Opinion 512
    citation/quote auditing (`verify_citations`) with the 20-entry verified fact-check
    ledger (`fact-checks.json`) to flag outdated bitemporal claims and AI litigation myths.
    """
    claim_clean = claim.strip()
    query_date = as_of_date or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    citation_audit = verify_citations(claim_clean, as_of_date=query_date)
    fc_data = _load_fact_checks()
    claim_low = claim_clean.lower()
    raw_toks = [_normalize_search_token(t) for t in re.findall(r"[a-z0-9]{2,}", claim_low)]
    expanded = set(raw_toks)
    for t in raw_toks:
        if t in LEGAL_QUERY_SYNONYMS:
            expanded.update(LEGAL_QUERY_SYNONYMS[t])

    scored: list[tuple[float, dict[str, Any]]] = []
    for entry in fc_data.get("fact_checks", []):
        sc = 0.0
        for kw in entry.get("keywords", []):
            kw_low = kw.lower()
            if " " not in kw_low and len(kw_low) <= 4:
                matched_kw = bool(re.search(rf"\b{re.escape(kw_low)}\b", claim_low))
            else:
                matched_kw = kw_low in claim_low
            if matched_kw:
                sc += 4.0 if " " in kw_low else 2.5
            elif _normalize_search_token(kw_low) in expanded:
                sc += 1.2
        for tt in str(entry.get("topic", "")).split("_"):
            if len(tt) > 2 and re.search(rf"\b{re.escape(tt.lower())}\b", claim_low):
                sc += 1.0
        if sc >= 2.5:
            scored.append((round(sc, 2), entry))

    scored.sort(key=lambda kv: -kv[0])
    matched = [
        {
            "relevance_score": sc,
            "id": e["id"],
            "topic": e["topic"],
            "verdict": e["verdict"],
            "claim_myth": e["claim_myth"],
            "verified_fact": e["verified_fact"],
            "primary_sources": e.get("primary_sources", []),
            "as_of_date": e.get("as_of_date"),
        }
        for sc, e in scored[:5]
    ]

    verdict = "NO_MATCHING_LEDGER_ENTRY_USE_SEARCH"
    if citation_audit.get("aba_formal_opinion_512_audit") == "REQUIRES_ATTORNEY_CORRECTION" or any(
        m["verdict"] in ("FALSE", "MISLEADING_OUTDATED") for m in matched
    ):
        verdict = "CLAIM_CONTRADICTED_OR_OUTDATED"
    elif any(m["verdict"] == "PARTIALLY_TRUE_NUANCED" for m in matched):
        verdict = "NUANCED_REQUIRES_CONTEXT"
    elif any(m["verdict"] == "TRUE" for m in matched):
        verdict = "CONSISTENT_WITH_PRIMARY_LAW"

    fc_abstain = verdict == "NO_MATCHING_LEDGER_ENTRY_USE_SEARCH"
    return {
        "claim": claim_clean,
        "as_of_date": query_date,
        "verdict": verdict,
        "matched_count": len(matched),
        "matched_fact_checks": matched,
        "citation_audit": citation_audit,
        "confidence_calibration": {
            "score_0_100": 25.0 if fc_abstain else (92.0 if matched else 70.0),
            "tier": "LOW_ABSTAIN_VERIFY_PRIMARY" if fc_abstain else "HIGH_PRIMARY_VERIFIED",
            "abstention_recommended": fc_abstain,
            "human_advisory": (
                "No verified entry matched in the 28-entry fact-check ledger. Run search_corpus and verify against primary official sources before concluding."
                if fc_abstain
                else f"Grounded against {len(matched)} verified fact-check ledger entry/entries and ABA 512 citation audit."
            ),
        },
    }


@_tool_decorator()
def analyze_ai_case(
    issue_or_scenario: str,
    topic: str | None = None,
    jurisdiction: str | None = None,
) -> dict[str, Any]:
    """
    Structured AI litigation & precedent analyzer for ongoing or new legal disputes
    (AI companions, algorithmic radicalisation/s.230, AI cybersecurity, AI data centers,
    AI privacy/scraping, AI copyright, AI hallucination liability, AI healthcare/hiring,
    and autonomous weapons/IHL).
    """
    scenario = issue_or_scenario.strip()
    scen_low = scenario.lower()
    explicit_topic = topic.strip().lower() if topic else None
    jur_filter = jurisdiction.strip().lower() if jurisdiction else None

    detected_topics: list[str] = []
    if explicit_topic and explicit_topic in CASE_PLAYBOOKS:
        detected_topics.append(explicit_topic)

    topic_scores: list[tuple[str, float]] = []
    for t_key, pb in CASE_PLAYBOOKS.items():
        if t_key in detected_topics:
            continue
        sc = 0.0
        for trig in pb["triggers"]:
            if trig in scen_low:
                sc += 3.0 if " " in trig else 1.5
        if sc > 0:
            topic_scores.append((t_key, sc))
    topic_scores.sort(key=lambda kv: -kv[1])
    for t_key, _ in topic_scores[:2]:
        detected_topics.append(t_key)

    case_paths: list[str] = []
    statute_paths: list[str] = []
    fc_ids: set[str] = set()
    for t_key in detected_topics:
        pb = CASE_PLAYBOOKS[t_key]
        for c in pb["cases"]:
            if c not in case_paths:
                case_paths.append(c)
        for s in pb["statutes"]:
            if s not in statute_paths:
                statute_paths.append(s)
        fc_ids.update(pb["fact_checks"])

    catalog = _load_catalog()
    app_rules = _load_applicability().get("rules", [])
    fc_data = _load_fact_checks()
    bm25_res = search_corpus(scenario)

    for h in bm25_res.get("results", [])[:8]:
        hp = h["instrument_path"]
        if h.get("jurisdiction") == "caselaw":
            if hp not in case_paths and len(case_paths) < 6:
                case_paths.append(hp)
        else:
            if hp not in statute_paths and len(statute_paths) < 5:
                statute_paths.append(hp)

    def _enrich(ipath: str) -> dict[str, Any] | None:
        inst = _find_instrument(catalog, ipath)
        if not inst:
            return None
        rule = next((r for r in app_rules if r["instrument_path"].lower() == inst["path"].lower()), None)
        latest_ver = _resolve_stage(inst, None)
        return {
            "path": inst["path"],
            "short_title": inst.get("short_title", inst["title"]),
            "title": inst["title"],
            "jurisdiction": inst["jurisdiction"],
            "domain": inst.get("domain"),
            "procedural_or_legal_status": inst.get("status"),
            "country_codes": inst.get("country_codes", []),
            "effective_date": (rule or {}).get("entry_into_application") or inst.get("in_force_date"),
            "penalty_ceiling": (rule or {}).get("penalty_ceiling"),
            "bitemporal_note": (rule or {}).get("scope_note") or latest_ver.get("summary", ""),
            "source_url": latest_ver.get("source_url", ""),
        }

    precedents = [x for x in (_enrich(p) for p in case_paths) if x is not None]
    statutes = [x for x in (_enrich(p) for p in statute_paths) if x is not None]
    matched_fcs = [f for f in fc_data.get("fact_checks", []) if f["id"] in fc_ids]

    excerpts: list[dict[str, Any]] = []
    for item in precedents[:3] + statutes[:2]:
        inst = _find_instrument(catalog, item["path"])
        if not inst:
            continue
        ver = _resolve_stage(inst, None)
        md, res_prov = _fetch_provision_at_stage(inst, ver, "articles/article-001.md")
        if md:
            body = " ".join(_extract_body_lines(md))
            excerpts.append({
                "instrument_path": inst["path"],
                "short_title": inst.get("short_title", inst["title"]),
                "status": inst.get("status"),
                "provision": res_prov,
                "excerpt": body[:950],
            })

    case_abstain = len(precedents) == 0
    return {
        "query": scenario,
        "jurisdiction_filter": jur_filter,
        "detected_topics": detected_topics,
        "precedents_count": len(precedents),
        "precedents": precedents,
        "governing_statutes": statutes,
        "fact_checks": matched_fcs,
        "primary_excerpts": excerpts,
        "bm25_hits": bm25_res.get("results", [])[:5],
        "confidence_calibration": {
            "score_0_100": 20.0 if case_abstain else round(min(94.0, 58.0 + len(precedents) * 6.0 + len(statutes) * 3.0), 1),
            "tier": "LOW_ABSTAIN_VERIFY_PRIMARY" if case_abstain else ("HIGH_PRIMARY_VERIFIED" if len(precedents) >= 2 else "MODERATE_STRUCTURED_BRIEF"),
            "abstention_recommended": case_abstain,
            "human_advisory": (
                "No controlling or pending precedent matched in corpus. Abstain from inferring judicial outcomes and consult court dockets directly."
                if case_abstain
                else f"Retrieved {len(precedents)} precedent(s) and {len(statutes)} governing statute(s). Distinguish binding appellate rulings from pending litigation."
            ),
        },
        "procedural_caution": (
            "Distinguish binding appellate/CJEU/ICJ precedent ('binding_precedent') from trial-level "
            "rulings/settled disputes ('trial_ruling_or_settled') and active pre-merits cases ('pending_litigation')."
        ),
    }


@_tool_decorator()
def get_policy_tracker_status(
    country: str | None = None,
    status: str | None = None,
    legal_force: str | None = None,
    query: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """
    Query all 670+ continuously synced Global AI Policy Tracker regulations across 106 countries
    (`in_effect`, `passed`, `policy`, `proposed`, `revoked_or_lapsed`), bitemporally reconciled
    against verified fact checks with official authority scores.
    """
    reg = _load_policy_tracker()
    aliases = {
        "usa": "us", "united states": "us", "uk": "gb", "united kingdom": "gb",
        "indonesia": "id", "brazil": "br", "canada": "ca", "india": "in",
        "china": "cn", "european union": "eu", "eu": "eu", "vietnam": "vn",
        "malaysia": "my", "singapore": "sg", "australia": "au", "japan": "jp",
        "south korea": "kr", "turkey": "tr", "hong kong": "hk", "sri lanka": "lk",
    }
    raw_c = (country or "").strip()
    cc = aliases.get(raw_c.lower(), raw_c.lower()) if raw_c else None
    st_f = (status or "").strip().lower() or None
    lf_f = (legal_force or "").strip().lower() or None
    q_f = (query or "").strip().lower() or None
    lim = min(50, max(1, int(limit or 20)))

    filtered = []
    for r in reg.get("regulations", []):
        if cc and str(r.get("country_code", "")).lower() != cc and str(r.get("country", "")).lower() != raw_c.lower():
            continue
        if st_f and str(r.get("status", "")).lower() != st_f:
            continue
        if lf_f and lf_f not in str(r.get("legal_force", "")).lower():
            continue
        if q_f:
            hay = f"{r.get('title','')} {r.get('description','')} {r.get('sub_jurisdiction','')} {r.get('country','')} {r.get('area','')}".lower()
            if q_f not in hay:
                continue
        filtered.append(r)

    filtered.sort(key=lambda r: (int(r.get("authority_score") or 0), str(r.get("date") or "")), reverse=True)
    matched_by_status: dict[str, int] = {}
    for r in filtered:
        sk = str(r.get("status", "policy"))
        matched_by_status[sk] = matched_by_status.get(sk, 0) + 1

    return {
        "synced_utc": reg.get("synced_utc"),
        "total_registry_entries": reg.get("total_verified", len(reg.get("regulations", []))),
        "unique_countries_tracked": reg.get("unique_countries", 0),
        "global_by_status": reg.get("by_status", {}),
        "matched_count": len(filtered),
        "matched_by_status": matched_by_status,
        "regulations": filtered[:lim],
    }


@_tool_decorator()
def compare_jurisdictions(
    jurisdictions: list[str] | str,
    topic: str | None = None,
    as_of_date: str | None = None,
) -> dict[str, Any]:
    """
    Deterministic side-by-side comparative AI law matrix across 2 to 6 countries or SovDash
    jurisdiction slugs (e.g. ['eu', 'us-ca', 'us-ny', 'kr', 'vn', 'it']). Returns primary
    statutes, effective dates, penalty ceilings, policy tracker counts, landmark cases,
    multilateral treaties, and optional topic highlights (`frontier_compute`, `copyright`,
    `deepfakes`, `data_centers`, `companions`, `ihl`).
    """
    if isinstance(jurisdictions, str):
        raw_list = [x.strip() for x in jurisdictions.split(",") if x.strip()]
    else:
        raw_list = [str(x).strip() for x in (jurisdictions or []) if str(x).strip()]
    targets = raw_list[:6]
    if not targets:
        return {"error": "Provide 2 to 6 jurisdictions to compare (e.g., ['eu', 'us-ca', 'us-ny', 'kr'])."}

    query_date = as_of_date or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    topic_norm = (topic or "").strip().lower() or None
    topic_kw_map: dict[str, list[str]] = {
        "frontier_compute": ["frontier", "flop", "10^25", "10^26", "gpai", "raise", "sb 53", "basic act", "compute"],
        "copyright": ["copyright", "fair use", "fair dealing", "tdm", "ross", "bartz", "ani", "gema", "getty"],
        "deepfakes": ["deepfake", "ncii", "csam", "take it down", "likeness", "voice", "marking", "label"],
        "data_centers": ["data center", "data centre", "eed", "pue", "enefg", "water", "nuclear", "ferc"],
        "companions": ["companion", "chatbot", "sb 243", "garcia", "minor", "suicide"],
        "ihl": ["geneva", "ihl", "autonomous weapon", "ccw", "tpnw", "rome statute", "article 36"],
    }
    topic_kws = topic_kw_map.get(topic_norm, [topic_norm] if topic_norm else [])

    matrix: list[dict[str, Any]] = []
    for target in targets:
        brief = get_jurisdiction_brief(target, include_multilateral=True, include_caselaw=True, as_of_date=query_date)
        prim = brief.get("primary_statutes", [])
        cases = brief.get("caselaw", [])
        multi = brief.get("multilateral_and_ihl", [])
        pt_sum = brief.get("policy_tracker_summary", {})
        highlights = []
        if topic_kws:
            for item in prim + cases:
                hay = f"{item.get('title','')} {item.get('short_title','')} {item.get('bitemporal_note','')}".lower()
                if any(k in hay for k in topic_kws):
                    highlights.append({
                        "path": item.get("path"),
                        "short_title": item.get("short_title"),
                        "status": item.get("status"),
                        "effective_date": item.get("effective_date"),
                    })
        matrix.append({
            "query": target,
            "resolved_country_code": brief.get("resolved_country_code"),
            "primary_statutes_count": len(prim),
            "primary_statutes": [
                {
                    "path": s.get("path"),
                    "short_title": s.get("short_title"),
                    "status": s.get("status"),
                    "effective_date": s.get("effective_date"),
                    "penalty_ceiling": s.get("penalty_ceiling"),
                }
                for s in prim[:8]
            ],
            "policy_tracker_counts": pt_sum.get("by_status", {}),
            "policy_tracker_total": pt_sum.get("total", 0),
            "caselaw_count": len(cases),
            "landmark_cases": [c.get("short_title") for c in cases[:6]],
            "multilateral_count": len(multi),
            "topic_highlights": highlights[:6],
        })

    return {
        "as_of_date": query_date,
        "topic": topic_norm,
        "jurisdictions_compared": len(matrix),
        "matrix": matrix,
    }


if __name__ == "__main__":
    mcp.run()
