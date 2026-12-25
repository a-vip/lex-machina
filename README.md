# `lex-machina` v7.0 — Self-Improving Agentic 254+ Instrument AI Law, Policy Tracker (673 Entries / 106 Countries), Hybrid GraphRAG/RRF & 140+ Case Git Corpus + MCP Engine

[![01 - Ingest & Build Corpus](https://github.com/a-vip/lex-machina/actions/workflows/01-ingest-and-build-corpus.yml/badge.svg)](https://github.com/a-vip/lex-machina/actions/workflows/01-ingest-and-build-corpus.yml)
[![02 - Verify Search & Provenance](https://github.com/a-vip/lex-machina/actions/workflows/02-build-search-index.yml/badge.svg)](https://github.com/a-vip/lex-machina/actions/workflows/02-build-search-index.yml)
[![03 - LexMachina-Eval (245+ Case Benchmark)](https://github.com/a-vip/lex-machina/actions/workflows/03-run-legal-evals.yml/badge.svg)](https://github.com/a-vip/lex-machina/actions/workflows/03-run-legal-evals.yml)
[![05 - Interactive Web Explorer & Registries](https://github.com/a-vip/lex-machina/actions/workflows/05-publish-registries-and-pages.yml/badge.svg)](https://a-vip.github.io/lex-machina/)
[![07 - Autonomous Regulatory Radar & Drift Watchdog](https://github.com/a-vip/lex-machina/actions/workflows/07-regulatory-radar-and-drift.yml/badge.svg)](https://github.com/a-vip/lex-machina/actions/workflows/07-regulatory-radar-and-drift.yml)
[![08 - Self-Learning Hallucination Flywheel](https://github.com/a-vip/lex-machina/actions/workflows/08-self-learning-flywheel.yml/badge.svg)](https://github.com/a-vip/lex-machina/actions/workflows/08-self-learning-flywheel.yml)
[![Companion Agent Skills](https://img.shields.io/badge/Skills_Suite-a--vip%2Flex--machina--skills-blueviolet.svg)](https://github.com/a-vip/lex-machina-skills)
[![Zero Data Retention](https://img.shields.io/badge/Privacy-Zero_Data_Retention_(ZDR)-brightgreen.svg)](WHITEPAPER.md)

**Live 8-Tab Zero-Data-Retention Web Explorer**: **[https://a-vip.github.io/lex-machina/](https://a-vip.github.io/lex-machina/)** *(includes 1-click **Connect & Teach Your AI** + **Live Regulatory Radar & 28-Entry Fact-Check Ledger**)*  
**Live Remote Edge MCP Endpoint**: **`https://lex-machina.aviperera0.workers.dev/mcp`** (`GET /health`, `14` MCP tools, `12` resources, `10` REST endpoints incl. `GET /api/policy-tracker` & `GET /api/compare`) · **[How to Teach Any AI Guide](https://github.com/a-vip/lex-machina-skills/blob/main/TEACH_YOUR_AI.md)**  
**`lex-machina` v7.0** is a **closed-loop, self-improving, agentic, bitemporal, cryptographically verified, full-text Git corpus, Hybrid GraphRAG/RRF search engine, comparative law matrix, AI litigation analyzer, and deterministic fact-checker** spanning **254+ authoritative global instruments** across **106+ jurisdictions** — including the **2025–2026 global AI law wave** (**NY RAISE Act**, **EU GPAI Code of Practice**, **EU Product Liability Directive 2024/2853**, **Italy Law 132/2025**, **Vietnam AI Law 134/2025 & DTI 71/2025**, **Peru DS 115-2025-PCM & Law 32314**, **Taiwan AI Basic Act 2026**, **India DPDP Rules 2025 & MeitY Guidelines**, **Denmark Deepfake Copyright Amendment**, **Australia National AI Plan & CA–AU MoU**), **673 Global AI Policy Tracker entries**, **140+ Landmark Global Court Cases** (*Thomson Reuters v. Ross* 3rd Cir. Sept 2026, *Bartz v. Anthropic* \$1.5B, *Kadrey v. Meta*, *ANI Media v. OpenAI* Delhi HC July 2026, *Raw Story v. OpenAI* 2nd Cir., *UMG v. Suno/Udio*, *Beijing Internet Court* 2025–2026, *ICO v. Clearview* UK UT/€90M+ EU fines, *Garcia v. Character.AI*, *Anderson v. TikTok*, *Getty v. Stability*, *GEMA v. OpenAI*, CJEU, ECHR, ICJ), and **28 Primary-Source Fact Checks**, verified by **245+ automated `LexMachina-Eval` CI cases**.

---

## Why No Competitor on Earth Has Built This — And Why `lex-machina` v3.0 Sets the Global Benchmark

In preregistered empirical audits (*Hallucination-Free?*, *Journal of Empirical Legal Studies* 2025; *Benchmarking Legal RAG*, 2026; *"There's No Free Benchmark"*, *PNAS* 2026), **Stanford RegLab** proved that proprietary multi-billion-dollar legal AI platforms still hallucinate at **17% (Lexis+ AI)** to **33% (Westlaw AI)**—primarily through **misgrounding**—while scoring only **58%–64%** on multi-jurisdictional statutory surveys. Meanwhile, open-source EU AI Act MCP servers (`SonnyLabs`, `Disclos`, `eucomplyhub`) rely on static hardcoded summaries with no primary XML/PDF ingestion, no legislative drafting history, no case law, no bitemporal enforceability logic, and no citation verification.

**No commercial publisher, academic repository, civic-tech law repo, or open-source MCP server on Earth combines all eight architectural breakthroughs unified in `lex-machina` v3.0:**

| Capability | Westlaw AI / Lexis+ AI | Open EU AI Act MCPs (`SonnyLabs` / `Disclos`) | Civic-Tech Git (`Bundesgit`) | **`lex-machina` v3.0 (This Engine)** |
| :--- | :---: | :---: | :---: | :---: |
| **Full-Text Primary Ingestion Across 27 Regimes** (EUR-Lex CELLAR XHTML/Akoma Ntoso `eId`, EC 2025 PDFs, Consilium/UN/CoE/NIST/IMDA/UK PDFs, TX Enrolled HTML, China CAC HTML, Geneva I–IV & AP I–II) | Proprietary Black Box | Hardcoded summaries only | Single-country statutes | **45+ full-primary stages + truthful `provenance_mode`** |
| **Binding Judicial Precedent Linked to Statutes** (CJEU *SCHUFA* C-634/21, *Schrems II* C-311/18, *Meta* C-252/21, *La Quadrature du Net* C-511/18 + ICJ *Nuclear Weapons 1996*) | Paid walled garden | None | None | **Verbatim CELLAR/UN primary judgments wired into `graph.json`** |
| **Cryptographic SHA-256 Primary Provenance & ELI/CELEX Permalinks** | No public digest | No | Commit hash only | **SHA-256 of exact upstream primary bytes + ELI/CELEX** |
| **4-Column Concordance + Token-Level Institutional `git blame`** (tracks renumbered norms like Proposal Art. 52 → Final Art. 50 across Python & Cloudflare Edge) | No | No | Line-level only; breaks on renumbering | **Token-level LCS/SequenceMatcher blame + 4-column concordance** |
| **Bitemporal Legal Enforceability Engine** (`Digital Omnibus 2026/1744`, `EO 14110` revocation, legacy grace cutoffs, South Korea 2026, Japan 2025, Brazil PL 2338 pending, CRA/TRAIGA/China 2025) | Partial manual alerts | Outdated 2024 dates | Publication time only | **Deterministic `check_applicability()` across 27 instruments** |
| **Live Verbatim Quote & ABA Formal Opinion 512 Anti-Hallucination Verifier** | 17%–33% hallucination (Stanford RegLab) | None | None | **Python MCP + Edge MCP + Live Browser Verifier + Claude `PostToolUse` hook** |
| **Planetary 5-Continent Coverage + UK↔US Cross-Dialect BM25** | Siloed paid modules | EU AI Act only | Single-country | **EU + US + China + UK + Korea + Japan + Brazil + Singapore + ISO 42001 + UN + CoE + IHL + CJEU/ICJ** |
| **150-Case Preregistered Open CI Benchmark (`LexMachina-Eval`) + Zero-Local-Disk ZDR** | Closed black box | None | Local clone required | **150 automated CI cases published live to `refs/heads/corpus` (< 500 KB local)** |

Read the complete technical specification in [**`WHITEPAPER.md`**](WHITEPAPER.md).

---

## Complete Planetary 27-Instrument Corpus (`src/catalog.json` v3.0)

### 1. European Union AI, Privacy & Cybersecurity Statutes (Full CELLAR XHTML + Official PDFs)
- **`eu/ai-act`**: Regulation (EU) 2024/1689 (Commission Proposal → Council General Approach → Parliament Mandate → Trilogue → Full 113-Art/180-Recital/13-Annex OJ Final) + Official 2025 Commission Prohibited Practices Guidelines PDF (`C(2025) 884`) + Official 2025 Commission GPAI Guidelines PDF + Live **Digital Omnibus `Regulation (EU) 2026/1744`** (`patch_mode`).
- **`eu/gdpr`**: Regulation (EU) 2016/679 (2012 Proposal → 2016 OJ Final → 2018 Corrigendum Consolidation).
- **`eu/cyber/cra`**: Regulation (EU) 2024/2847 Cyber Resilience Act (Proposal → OJ Final; Art. 14 ENISA live Sept 11, 2026; full Dec 11, 2027).
- **`eu/cyber/nis2`**: Directive (EU) 2022/2555 NIS2 Directive (Proposal → OJ Final; active Oct 18, 2024).
- **`eu/cyber/dora`**: Regulation (EU) 2022/2554 DORA (Proposal → OJ Final; active Jan 17, 2025; *lex specialis* over NIS2).

### 2. Binding International & EU Judicial Precedent (`caselaw/` — Verbatim CELLAR XHTML & UN ODS PDF)
- **`caselaw/cjeu/schufa-c-634-21`**: *SCHUFA Holding* (`62021CJ0634`, Dec 2023) — GDPR Art. 22(1) automated algorithmic scoring.
- **`caselaw/cjeu/schrems-ii-c-311-18`**: *Schrems II* (`62018CJ0311`, July 2020) — Cross-border AI/cloud data transfers, SCCs & surveillance limits.
- **`caselaw/cjeu/meta-bundeskartellamt-c-252-21`**: *Meta Platforms v Bundeskartellamt* (`62021CJ0252`, July 2023) — Competition + GDPR Art. 6/9 AI behavioral profiling.
- **`caselaw/cjeu/la-quadrature-du-net-c-511-18`**: *La Quadrature du Net* (`62018CJ0511`, Oct 2020) — Bulk communications retention & automated traffic analysis.
- **`caselaw/icj/nuclear-weapons-1996`**: *ICJ Nuclear Weapons Advisory Opinion* (`A/51/218`, July 1996) — Intransgressible IHL principles & Martens Clause applicability to all emerging weapons.

### 3. Multilateral Treaties & Complete International Humanitarian Law
- **`coe/ai-convention`**: Council of Europe Framework Convention on AI (`CETS 225`: Zero Draft → Consolidated → Adopted → 2026 EU Conclusion).
- **`coe/budapest-convention`**: Budapest Cybercrime Convention (`ETS 185`) & Second Additional Protocol (`CETS 224`).
- **`un/cybercrime-convention`**: UN Convention against Cybercrime / Hanoi Convention (`A/RES/79/243`, full 68 articles + Oct 2025 signing window / 40-ratification gate).
- **`un/ccw-laws`**: UN CCW GGE on LAWS (`2019` 11 Guiding Principles → `2023` Two-Tier Report → `2026` Seventh Review Conference).
- **`un/ai-governance`**: UNGA Resolution `A/RES/78/265` & Global Digital Compact (`A/RES/79/1`, Annex I).
- **`ihl/geneva-conventions`**: 1949 Fourth Geneva Convention (complete 159 articles incl. Art. 147 Grave Breaches) & 1977 Additional Protocol I (102 articles incl. Art. 36 New Weapons Reviews).
- **`ihl/geneva-conventions-i-iii`**: Complete verbatim 1949 Geneva Conventions I (64 arts), II (63 arts), and III (143 arts).
- **`ihl/additional-protocol-ii`**: Complete verbatim 1977 Additional Protocol II (28 articles, Non-International Armed Conflicts).

### 4. Planetary National AI Jurisdictions & Technical Standards
- **`national/us/nist-ai-rmf`**: NIST AI RMF 1.0 (`AI 100-1`), GenAI Profile (`AI 600-1`) & Jan 20, 2025 **EO 14110 Revocation**.
- **`national/us/state-ai-laws`**: Verbatim enrolled **Texas TRAIGA (`HB 149`)**, Colorado `SB 24-205` / `SB 26-189`, California `AB 2013` & `SB 53` (TFAIA).
- **`national/cn/cac-ai-measures`**: Verbatim official Chinese texts from `cac.gov.cn` across Order 9 (35 arts), Order 12 (25 arts), Order 15 GenAI (24 arts), and **Sept 1, 2025 AI Labeling Measures (`GB 45438-2025`, 14 arts)**.
- **`national/uk/ai-governance`**: Official UK DSIT AI White Paper PDF, UK AI Safety Institute (AISI) PDF & **Data (Use and Access) Act 2025 (c. 18)**.
- **`national/sg/agentic-ai-governance`**: Verbatim official 2026 **Singapore IMDA Model AI Governance Framework for Agentic AI** PDF.
- **`national/kr/ai-basic-act`**: **South Korea AI Basic Act** (Act No. 20676 & Presidential Decree No. 36053, effective Jan 22, 2026).
- **`national/jp/ai-promotion-act`**: **Japan AI Promotion Act** (Act No. 53 of 2025, fully in force Sept 1, 2025).
- **`national/br/ai-bill-pl2338`**: **Brazil AI Bill `PL 2338/2023`** (Senate-approved Dec 2024; pending Chamber of Deputies Special Committee review).
- **`standards/iso-iec-42001`**: **ISO/IEC 42001:2023** AI Management System (AIMS) global statutory crosswalk.

---

## 14 Read-Only MCP Tools + 12 MCP Resources + 10 Public REST Endpoints (`mcp_server/server.py` & `cloudflare_worker/`)

1. `list_instruments(jurisdiction, domain, country)` — Inventory across all 254+ instruments (`eu`, `caselaw`, `coe`, `un`, `ihl`, `national`, `standards`).
2. `get_jurisdiction_brief(country_or_slug, include_multilateral, include_caselaw, as_of_date)` — Complete sovereign legal dossier for any of 106+ countries or SovDash slugs, including `policy_tracker_summary`.
3. `get_provision(instrument_path, provision, as_of)` — Fast 3 KB per-stage retrieval with concordance resolution, linked recitals, and SHA-256 provenance.
4. `diff_provisions(instrument_path, provision, stage_a, stage_b)` — Concordance-aware legislative redline diffs.
5. `blame_provision(instrument_path, provision)` — Token- and clause-level institutional authorship (`SequenceMatcher` in Python; flat-array LCS in Cloudflare Edge).
6. `search_corpus(query, jurisdiction, country, domain)` — **Hybrid Contextual BM25 + Phrase/Title + Citation-Graph Authority RRF (`k=60`)** with UK↔US spelling normalization & 65+ legal acronym/case expansions.
7. `get_citation_graph(instrument_path)` — v3.0 GraphRAG incoming/outgoing cross-references, `authority_centrality`, `treatment_status`, and Recital-to-Article mappings.
8. `check_applicability(instrument_path, provision, as_of_date, placed_on_market_date)` — Bitemporal enforceability engine across 2025–2028 global dates.
9. `verify_citations(draft_text, as_of_date)` — Deterministic ABA Formal Opinion 512 verifier checking compound citations, verbatim quotes, revoked EO 14110, prorogued Canada C-27, pending CJEU cases, and pending Brazil PL 2338.
10. `get_provenance_audit(instrument_path)` — Full SHA-256 primary-source audit ledger.
11. `fact_check_legal_claim(claim, as_of_date)` — Combines `verify_citations` with the **28-entry** primary-source `fact-checks.json` ledger (also `GET /api/fact-check`).
12. `analyze_ai_case(issue_or_scenario, topic, jurisdiction)` — Structured litigation & precedent analyzer across 9 AI domains returning controlling vs. persuasive/pending rulings and primary excerpts (also `GET /api/case-analysis`, `GET /api/caselaw`).
13. `get_policy_tracker_status(country, status, query, limit)` — Query the autonomously reconciled Global AI Policy Tracker registry (`673` verified regulations across `106` countries; also `GET /api/policy-tracker`).
14. `compare_jurisdictions(jurisdictions, topic, as_of_date)` — Deterministic side-by-side matrix comparing 2–6 jurisdictions across statutes, effective dates, penalties, policy tracker counts, landmark cases, and topic highlights (also `GET /api/compare`).

### Closed-Loop Self-Improving Agentic Architecture (v7.0)
- **9 Official Zero-Key Radar Feeds** (`src/monitor/regulatory_radar.py`): EUR-Lex CELLAR Statutory Graph, CJEU Case-Law Graph, US Federal Register API, UK Legislation/GOV.UK Atom, NIST AI & ICJ Press Releases, **CourtListener US AI Opinions API**, **EC AI Office RSS**, **CoE CETS 225 Treaty Office Monitor**, and **arXiv Legal-AI Research Feed**.
- **Loop 2C — Self-Improving Agentic Engine** (`src/monitor/agentic_engine.py`): Computes `corpus_health_score` (0–100), flags high-authority coverage gaps, self-heals degraded links via Wayback availability probes (`lex://self-heal-ledger`), synthesizes deterministic regression tests (`evals/auto_regressions.jsonl`), empirically benchmarks Pure BM25 vs. Hybrid RRF (MRR@5 & Recall@10), and writes `monitor/agentic-improvement-report.json` (`lex://agentic-engine`).

### 1-Click Installation (Zero Local Corpus Storage)

#### Option A: Live Remote Streamable HTTP Edge MCP (Zero Install — Recommended)
Connect any MCP client (Claude Code, Cursor, Windsurf, ChatGPT, Agensi) directly to our **live, Zero-Data-Retention Cloudflare Workers edge server** (`GET https://lex-machina.aviperera0.workers.dev/health`):
```json
{
  "mcpServers": {
    "lex-machina": {
      "type": "http",
      "url": "https://lex-machina.aviperera0.workers.dev/mcp"
    }
  }
}
```

#### Option B: Local Stateless `uvx` stdio
```json
{
  "mcpServers": {
    "lex-machina": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/a-vip/lex-machina", "lex-machina-mcp"]
    }
  }
}
```
Pair with [**`a-vip/lex-machina-skills`**](https://github.com/a-vip/lex-machina-skills) (6 `agentskills.io` legal skills + `.claude-plugin/` + ABA Opinion 512 `PostToolUse` hook + [**`TEACH_YOUR_AI.md`**](https://github.com/a-vip/lex-machina-skills/blob/main/TEACH_YOUR_AI.md) no-code guide for lawyers & ChatGPT/Claude/Gemini users).

---

## Autonomous 3-Loop Planetary Evolution & Self-Learning Architecture (`v3.1`)

Lex Machina stays permanently fresh and continuously lowers hallucinations without unverified AI self-poisoning:

1. **Loop 1 — Upstream SHA-256 Drift & Fact-Check Watchdog ([Workflow 07](.github/workflows/07-regulatory-radar-and-drift.yml), Mon/Wed/Fri 05:00 UTC)**: Audits every official upstream government/court URL against `provenance.json`, publishes live `monitor/drift-audit.json` (`lex://drift-audit`), and triggers selective cache invalidation on Workflow 01 whenever an official source publishes an amendment or corrigendum.
2. **Loop 2 — Official Regulatory Discovery Radar + Autonomous Ingestion & Verification Gate ([Workflow 07](.github/workflows/07-regulatory-radar-and-drift.yml), Mon/Wed/Fri 05:00 UTC)**: Polls free official feeds (**EUR-Lex CELLAR SPARQL**, **US Federal Register API**, **UK Legislation.gov.uk Atom**, **CourtListener**, and **CoE CETS 225 Treaty Tracker**), plus **`src/monitor/autonomous_updater.py`** (6-stage noise/bitemporal/schema verification gate over `global-ai-policy-tracker`, `sovdash-caselaw-engine`, and `sovdash-regwatch`), auto-promoting verified EUR-Lex/CJEU rulings and committing updates with zero human intervention before dispatching Workflow 01.
3. **Loop 3 — Verified Hallucination-to-Regression Self-Learning Flywheel ([Workflow 08](.github/workflows/08-self-learning-flywheel.yml), Sun 06:00 UTC + `verified-failure` issues)**: Converts confirmed LLM trial misses (Workflow 06) and vetted community reports into **permanent regression tests** in `evals/lexmachina_bench.jsonl` and targeted `SKILL.md` guardrail proposals — gated by strict CI verification before merging.

- **[Report an AI Hallucination (Train the Flywheel) ↗](https://github.com/a-vip/lex-machina/issues/new?template=report-hallucination.yml)**
- **[Propose a New Global AI / Cyber / Data / IHL Law or Landmark Case ↗](https://github.com/a-vip/lex-machina/issues/new?template=propose-new-law.yml)**

### Zero-Local-Disk Refspec Lock
```bash
git config remote.origin.fetch "+refs/heads/main:refs/remotes/origin/main"
```
