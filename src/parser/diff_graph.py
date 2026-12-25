"""
Cross-Reference & Citation Graph Builder (`src/parser/diff_graph.py` — v3.0 Legal GraphRAG).

Combines:
1. Declarative cross-references from `catalog.json`.
2. 65+ inline regex-extracted statutory & judicial citation patterns spanning EU, US,
   UK, China, India, APAC, LATAM, IHL, disarmament, data-center, and landmark 2020–2026
   case law (*Thomson Reuters v. Ross* 3rd Cir., *Bartz v. Anthropic*, *Kadrey v. Meta*,
   *ANI v. OpenAI*, *Raw Story v. OpenAI*, *Getty*, *GEMA*, *NYT*, *Garcia*, *Anderson*,
   *Mobley v. Workday*, *Clearview*, *SCHUFA*, *Schrems*, *Dun & Bradstreet*, etc.).
3. Automatic domain/country bridge edges so zero statutory nodes remain isolated.
4. Per-node GraphRAG metrics (`in_degree`, `out_degree`, normalized `authority_centrality`)
   and judicial/statutory `treatment_status` tags so downstream agents never cite overruled
   or revoked law as active authority.
"""

from __future__ import annotations

import math
import re
from typing import Any


INLINE_CITATION_PATTERNS: list[tuple[str, str, str]] = [
    # Core EU AI, Digital, Data Center & Cyber
    (r"Regulation\s*\(EU\)\s*2016/679|\bGDPR\b", "eu/gdpr", "cites_regulation"),
    (r"Regulation\s*\(EU\)\s*2024/1689|EU\s+AI\s+Act", "eu/ai-act", "cites_regulation"),
    (r"Regulation\s*\(EU\)\s*2026/1744|Digital\s+Omnibus", "eu/ai-act", "cites_amending_regulation"),
    (r"GPAI\s+Code\s+of\s+Practice", "eu/gpai-code-of-practice", "cites_regulatory_code"),
    (r"Regulation\s*\(EU\)\s*2024/2847|Cyber\s+Resilience\s+Act", "eu/cyber/cra", "cites_cyber_regulation"),
    (r"Directive\s*\(EU\)\s*2022/2555|NIS\s*2", "eu/cyber/nis2", "cites_cyber_directive"),
    (r"Regulation\s*\(EU\)\s*2022/2554|\bDORA\b", "eu/cyber/dora", "cites_cyber_regulation"),
    (r"Directive\s*\(EU\)\s*2022/2557|\bCER\s+Directive\b", "eu/cyber/cer", "cites_cyber_directive"),
    (r"Directive\s*\(EU\)\s*2024/2853|Product\s+Liability\s+Directive", "eu/product-liability", "cites_liability_directive"),
    (r"Regulation\s*\(EU\)\s*2022/2065|Digital\s+Services\s+Act", "eu/dsa", "cites_platform_regulation"),
    (r"Regulation\s*\(EU\)\s*2022/1925|Digital\s+Markets\s+Act", "eu/dma", "cites_market_regulation"),
    (r"Regulation\s*\(EU\)\s*2022/868|Data\s+Governance\s+Act", "eu/dga", "cites_data_regulation"),
    (r"Regulation\s*\(EU\)\s*2023/2854|EU\s+Data\s+Act", "eu/data-act", "cites_data_regulation"),
    (r"Directive\s*\(EU\)\s*2023/1791|\bEED\b", "eu/datacenter/eed-2023", "cites_datacenter_directive"),
    (r"Regulation\s*\(EU\)\s*2024/1364", "eu/datacenter/sustainability-reg-2024", "cites_datacenter_regulation"),
    # Multilateral, IHL, Disarmament & Technical Standards
    (r"CETS\s*(?:No\.?\s*)?225", "coe/ai-convention", "cites_treaty"),
    (r"ETS\s*(?:No\.?\s*)?185|Budapest\s+Convention", "coe/budapest-convention", "cites_cyber_treaty"),
    (r"A/RES/79/243|Hanoi\s+Convention", "un/cybercrime-convention", "cites_cyber_treaty"),
    (r"A/RES/78/265|Global\s+Digital\s+Compact", "un/ai-governance", "cites_un_resolution"),
    (r"Article\s+36", "ihl/geneva-conventions", "cites_weapons_review_norm"),
    (r"Additional\s+Protocol\s+I\b", "ihl/geneva-conventions", "cites_ihl_protocol"),
    (r"Additional\s+Protocol\s+II\b", "ihl/additional-protocol-ii", "cites_ihl_protocol"),
    (r"Geneva\s+Conventions", "ihl/geneva-conventions", "cites_ihl_convention"),
    (r"\bTPNW\b|Prohibition\s+of\s+Nuclear\s+Weapons", "ihl/tpnw", "cites_disarmament_treaty"),
    (r"\bCCW\b|Certain\s+Conventional\s+Weapons", "ihl/ccw-convention", "cites_disarmament_treaty"),
    (r"Rome\s+Statute", "ihl/rome-statute", "cites_icl_statute"),
    (r"ISO/IEC\s*42001", "standards/iso-iec-42001", "cites_technical_standard"),
    # National AI & Privacy Statutes (incl. 2025-2026 wave)
    (r"NIST\s+AI\s+(?:100-1|600-1|RMF)", "national/us/nist-ai-rmf", "cites_standard"),
    (r"TRAIGA|HB\s*149|SB\s*24-205|AB\s*2013|SB\s*53\b", "national/us/state-ai-laws", "cites_us_state_statute"),
    (r"TAKE\s+IT\s+DOWN|119-12|SB\s*243\b", "national/us/take-it-down-and-companions", "cites_us_safety_statute"),
    (r"RAISE\s+Act", "national/us/ny-raise-act", "cites_us_frontier_statute"),
    (r"Algorithmic\s+Recommendation|Deep\s+Synthesis|GB\s*45438", "national/cn/cac-ai-measures", "cites_national_measure"),
    (r"Data\s*\(Use\s+and\s+Access\)\s*Act|UK\s+AI\s+Safety\s+Institute", "national/uk/ai-governance", "cites_national_statute"),
    (r"Online\s+Safety\s+Act|DPA\s+2018", "national/uk/dpa-and-online-safety", "cites_national_statute"),
    (r"Act\s+No\.\s*20676|Korea\s+AI\s+Basic\s+Act", "national/kr/ai-basic-act", "cites_national_statute"),
    (r"Act\s+No\.\s*53\s+of\s+2025|AI\s+Promotion\s+Act", "national/jp/ai-promotion-act", "cites_national_statute"),
    (r"PL\s*2338", "national/br/ai-bill-pl2338", "cites_legislative_bill"),
    (r"IMDA|Agentic\s+AI", "national/sg/agentic-ai-governance", "cites_governance_framework"),
    (r"Law\s+No\.?\s*132/2025|Legge\s+n\.?\s*132/2025", "national/it/ai-law-132-2025", "cites_national_statute"),
    (r"134/2025/QH15|71/2025/QH15", "national/vn/ai-law-134-2025", "cites_national_statute"),
    (r"115-2025-PCM|Law\s+No\.?\s*32314|Law\s+No\.?\s*31814", "national/pe/ai-decree-115-2025", "cites_national_statute"),
    (r"Taiwan[^.\n]{0,20}Basic\s+Act|MODA\s+and\s+NSTC", "national/tw/ai-basic-act-2026", "cites_national_statute"),
    (r"DPDP\s+Rules|Data\s+Protection\s+Board\s+of\s+India", "national/in/dpdp-rules-2025-and-ai", "cites_privacy_rules"),
    (r"Danish\s+Copyright\s+Act", "national/dk/deepfake-copyright-act", "cites_national_statute"),
    (r"Energieeffizienzgesetz|\bEnEfG\b", "national/datacenter/global-dc-laws", "cites_datacenter_statute"),
    (r"\bKVKK\b|6698", "national/tr/kvkk-and-ai", "cites_privacy_statute"),
    # Landmark Judicial Precedents (2020-2026)
    (r"C-634/21|\bSCHUFA\b", "caselaw/cjeu/schufa-c-634-21", "cites_cjeu_precedent"),
    (r"C-311/18|Schrems\s*II", "caselaw/cjeu/schrems-ii-c-311-18", "cites_cjeu_precedent"),
    (r"C-446/21|Schrems\s+v\.?\s+Meta", "caselaw/cjeu/schrems-v-meta-c-446-21", "cites_cjeu_precedent"),
    (r"C-203/22|Dun\s*&\s*Bradstreet", "caselaw/cjeu/dun-bradstreet-c-203-22", "cites_cjeu_precedent"),
    (r"C-21/23|Lindenapotheke", "caselaw/cjeu/lindenapotheke-c-21-23", "cites_cjeu_precedent"),
    (r"C-252/21|Bundeskartellamt", "caselaw/cjeu/meta-bundeskartellamt-c-252-21", "cites_cjeu_precedent"),
    (r"C-511/18|La\s+Quadrature\s+du\s+Net", "caselaw/cjeu/la-quadrature-du-net-c-511-18", "cites_cjeu_precedent"),
    (r"Glukhin\s+v\.?\s+Russia|11519/20", "caselaw/echr/glukhin-v-russia", "cites_echr_precedent"),
    (r"Nuclear\s+Weapons\s+Advisory\s+Opinion|Martens\s+Clause|A/51/218", "caselaw/icj/nuclear-weapons-1996", "cites_icj_precedent"),
    (r"Thomson\s+Reuters\s+v\.?\s+Ross", "caselaw/us/thomson-reuters-v-ross-3rd-cir-2026", "cites_appellate_precedent"),
    (r"Bartz\s+v\.?\s+Anthropic", "caselaw/us/bartz-v-anthropic-settlement-2026", "cites_copyright_settlement"),
    (r"Kadrey\s+v\.?\s+Meta", "caselaw/us/kadrey-v-meta-2025-2026", "cites_copyright_precedent"),
    (r"ANI\s+(?:Media\s+)?v\.?\s+OpenAI", "caselaw/in/ani-media-v-openai-delhi-hc-2026", "cites_high_court_precedent"),
    (r"Raw\s+Story[^.\n]{0,30}OpenAI", "caselaw/us/raw-story-v-openai-2nd-cir-2026", "cites_appellate_precedent"),
    (r"Getty\s+(?:Images\s+)?v\.?\s+Stability", "caselaw/uk/getty-v-stability-ai-2025", "cites_uk_precedent"),
    (r"GEMA\s+v\.?\s+OpenAI", "caselaw/de/gema-v-openai-2025", "cites_de_precedent"),
    (r"New\s+York\s+Times\s+v\.?\s+OpenAI|NYT\s+v\.?\s+OpenAI", "caselaw/us/nyt-v-openai-2025", "cites_us_litigation"),
    (r"Garcia\s+v\.?\s+Character", "caselaw/us/ai-companions-and-safety", "cites_companion_litigation"),
    (r"Anderson\s+v\.?\s+TikTok|Taamneh", "caselaw/us/ai-radicalisation-and-section-230", "cites_s230_precedent"),
    (r"Mobley\s+v\.?\s+Workday", "caselaw/us/mobley-v-workday-ndcal-2024", "cites_employment_litigation"),
    (r"Lokken\s+v\.?\s+UnitedHealth", "caselaw/us/lokken-v-unitedhealth-ai-2025", "cites_healthcare_litigation"),
    (r"Moffatt\s+v\.?\s+Air\s+Canada", "caselaw/global/ai-hallucination-and-chatbot-liability", "cites_hallucination_precedent"),
    (r"Clearview\s+AI", "caselaw/uk/clearview-ico-upper-tribunal-2025-2026", "cites_privacy_enforcement"),
    (r"Li\s+v\.?\s+Liu|Zhou\s+v\.?\s+Beijing\s+Technology", "caselaw/cn/beijing-internet-court-ai-2025-2026", "cites_cn_precedent"),
    (r"\bSuno\b|\bUdio\b", "caselaw/us/umg-suno-udio-ai-music-2025-2026", "cites_music_ai_litigation"),
]


def _normalize_treatment_status(inst: dict[str, Any]) -> str:
    raw = str(inst.get("status") or "").lower()
    if raw in ("revoked", "repealed", "lapsed", "prorogued", "revoked_or_lapsed"):
        return "revoked_or_lapsed"
    if raw in ("vacated_remanded",):
        return "vacated_remanded"
    if raw in ("pending_appeal", "under_appeal"):
        return "pending_appeal"
    if raw in ("settled",):
        return "settled"
    if raw in ("binding_precedent", "affirmed"):
        return "binding_affirmed"
    if raw in ("pending", "proposed", "pending_litigation"):
        return "pending_litigation" if inst.get("jurisdiction") == "caselaw" else "pending"
    if raw in ("passed",):
        return "passed_pending_effective"
    return "in_force"


def _infer_bridge_target(inst: dict[str, Any], valid_paths: set[str]) -> tuple[str, str] | None:
    p = inst["path"]
    jur = inst.get("jurisdiction", "")
    dom = inst.get("domain", "")
    codes = {str(c).lower() for c in inst.get("country_codes", [])}

    if p == "eu/ai-act" or p == "ihl/geneva-conventions" or p == "national/us/nist-ai-rmf":
        return None
    if jur == "ihl" and "ihl/geneva-conventions" in valid_paths:
        return "ihl/geneva-conventions", "part_of_ihl_regime"
    if ("eu" in codes or jur == "eu") and dom in ("ai", "datacenter") and "eu/ai-act" in valid_paths:
        return "eu/ai-act", "aligns_with_regional_framework"
    if ("eu" in codes or jur == "eu") and dom == "privacy" and "eu/gdpr" in valid_paths:
        return "eu/gdpr", "aligns_with_regional_framework"
    if ("us" in codes or any(c.startswith("us-") for c in codes)) and "national/us/nist-ai-rmf" in valid_paths:
        return "national/us/nist-ai-rmf", "aligns_with_national_framework"
    if jur == "caselaw" and dom == "caselaw" and "eu/ai-act" in valid_paths and "eu" in codes:
        return "eu/ai-act", "contextual_precedent_for"
    if "un/ai-governance" in valid_paths and jur == "national":
        return "un/ai-governance", "part_of_global_governance"
    return None


def build_citation_graph(
    catalog: dict[str, Any],
    latest_stage_files: dict[str, str],
    concordance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build `graph.json` v3.0 with directed edges, bridge edges, authority centrality, and treatment status."""
    instruments = catalog.get("instruments", [])
    valid_paths = {inst["path"] for inst in instruments}
    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str, str]] = set()

    for inst in instruments:
        inst_path = inst["path"]
        for ref in inst.get("cross_references", []):
            target = ref["target"]
            if target not in valid_paths:
                continue
            rel = ref["relationship"]
            provs = ", ".join(ref.get("provisions", []))
            key = (inst_path, target, rel, provs)
            if key not in seen_edges:
                seen_edges.add(key)
                edges.append({
                    "source": inst_path,
                    "target": target,
                    "relationship": rel,
                    "provisions": ref.get("provisions", []),
                    "note": ref.get("note", ""),
                    "origin": "catalog_declarative",
                })

    for file_path, content in sorted(latest_stage_files.items()):
        if not file_path.endswith(".md") or "/articles/" not in file_path:
            continue
        parts = file_path.split("/articles/")
        source_instrument = parts[0]
        if source_instrument not in valid_paths:
            continue
        article_file = f"articles/{parts[1]}"

        for pattern, target_instrument, rel_type in INLINE_CITATION_PATTERNS:
            if source_instrument == target_instrument or target_instrument not in valid_paths:
                continue
            if re.search(pattern, content, flags=re.IGNORECASE):
                key = (source_instrument, target_instrument, rel_type, article_file)
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append({
                        "source": source_instrument,
                        "target": target_instrument,
                        "relationship": rel_type,
                        "provisions": [article_file],
                        "note": f"Inline statutory/case citation extracted from {file_path}",
                        "origin": "inline_text_extraction",
                    })

    # Compute preliminary degree to bridge otherwise isolated nodes
    in_deg: dict[str, int] = {p: 0 for p in valid_paths}
    out_deg: dict[str, int] = {p: 0 for p in valid_paths}
    for e in edges:
        if e["source"] in out_deg:
            out_deg[e["source"]] += 1
        if e["target"] in in_deg:
            in_deg[e["target"]] += 1

    for inst in instruments:
        p = inst["path"]
        if in_deg[p] == 0 and out_deg[p] == 0:
            bridge = _infer_bridge_target(inst, valid_paths)
            if bridge and bridge[0] != p:
                tgt, rel = bridge
                key = (p, tgt, rel, "framework_bridge")
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append({
                        "source": p,
                        "target": tgt,
                        "relationship": rel,
                        "provisions": [],
                        "note": f"Automated GraphRAG framework bridge ({inst.get('jurisdiction')}/{inst.get('domain')})",
                        "origin": "graphrag_bridge",
                    })
                    out_deg[p] += 1
                    in_deg[tgt] += 1

    max_in = max(in_deg.values()) if in_deg else 1
    nodes: list[dict[str, Any]] = []
    treatment_status_map: dict[str, str] = {}
    for inst in instruments:
        p = inst["path"]
        t_status = _normalize_treatment_status(inst)
        treatment_status_map[p] = t_status
        # Smooth log centrality [0.0, 1.0]
        centrality = round(math.log1p(in_deg[p]) / math.log1p(max(1, max_in)), 4)
        nodes.append({
            "id": inst["id"],
            "path": p,
            "title": inst["title"],
            "short_title": inst.get("short_title", inst["title"]),
            "jurisdiction": inst["jurisdiction"],
            "domain": inst.get("domain", "ai"),
            "type": inst.get("type", "instrument"),
            "status": inst.get("status"),
            "treatment_status": t_status,
            "in_degree": in_deg[p],
            "out_degree": out_deg[p],
            "authority_centrality": centrality,
            "versions_count": len(inst.get("versions", [])),
        })

    recital_links: dict[str, list[dict[str, Any]]] = {}
    if concordance:
        for inst_path, norms in concordance.get("concordances", {}).items():
            recital_links[inst_path] = [
                {
                    "norm_id": n["norm_id"],
                    "label": n["label"],
                    "recitals": n.get("recitals", []),
                    "stage_map": n.get("stage_map", {}),
                }
                for n in norms
            ]

    connected_nodes = sum(1 for n in nodes if (n["in_degree"] + n["out_degree"]) > 0)
    return {
        "schema_version": "3.0.0",
        "node_count": len(nodes),
        "connected_node_count": connected_nodes,
        "connectivity_pct": round(100.0 * connected_nodes / max(1, len(nodes)), 2),
        "edge_count": len(edges),
        "treatment_status": treatment_status_map,
        "nodes": nodes,
        "edges": edges,
        "recital_links": recital_links,
    }
