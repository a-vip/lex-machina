# Lex Machina v5.0: Planetary Bitemporal Git Provenance, Live AI Litigation Precedent Analysis, Deterministic Fact-Checking, and Zero-Bias Human Validation for Legal AI

**Technical Architecture, Empirical System Verification & Unbiased Evaluation Whitepaper (Edition 2026.12 — v5.0.0)**  
*Avi Perera / Lex Machina Consortium — [`a-vip/lex-machina`](https://github.com/a-vip/lex-machina) · [`a-vip/lex-machina-skills`](https://github.com/a-vip/lex-machina-skills) · Integrated in [`app.sovdash.com`](https://app.sovdash.com)*  
**Live Explorer**: [https://a-vip.github.io/lex-machina/](https://a-vip.github.io/lex-machina/) · **Unbiased Human Validation Workbench**: [https://a-vip.github.io/lex-machina/validate.html](https://a-vip.github.io/lex-machina/validate.html) · **Edge MCP**: `https://lex-machina.aviperera0.workers.dev/mcp`

---

## Abstract

Empirical legal-informatics audits—most notably Stanford RegLab's preregistered evaluations (*Hallucination-Free?*, *Journal of Empirical Legal Studies*, 2025; *Benchmarking Legal RAG*, 2026; *"There's No Free Benchmark"*, *PNAS*, 2026)—demonstrate that commercial legal AI platforms still exhibit substantial hallucination rates driven by **misgrounding**, **temporal collapse**, **renumbering blindness**, and **procedural overclaiming**. Simultaneously, self-evaluation benchmarks evaluated solely by deterministic string checks or LLM-as-a-judge loops cannot certify real-world legal soundness without independent human verification.

**Lex Machina v5.0** addresses both the infrastructure problem and the evaluation-bias problem through a seven-layer open architecture spanning **110 planetary instruments**, **146 chronological legislative/judicial commits**, **75 verbatim primary-source stages**, **3,313 indexed provisions** across **90+ sovereign jurisdictions**, **30 landmark court rulings and active litigation dossiers**, **20 primary-source verified legal fact checks**, **12 read-only MCP tools**, **8 MCP resources**, and **8 public REST endpoints** deployed under strict **Zero Data Retention (ZDR)**:

1. **Cryptographically Hashed Full-Text Primary Ingestion**: EUR-Lex CELLAR Akoma Ntoso XHTML (`eId` + multi-part HTTP 300 merger), CJEU Formex XHTML (`CELEX 6...`), UN/CoE/NIST/UK/Singapore IMDA PDFs, US state HTML (`Texas TRAIGA HB 149`), PRC CAC Chinese statutory HTML (`第一条`–`第三十五条`), and IHL treaties (Geneva I–IV, AP I–II, CCW, TPNW, Rome Statute), alongside structured litigation dossiers (`global_dossier`), with transparent `provenance_mode` separation.
2. **4-Column Normative Concordance & Token-Level Institutional `git blame`**: Resolves renumbered provisions across legislative drafts (`Proposal → Council → Parliament → Trilogue → Official Journal → Amending Acts`) via Python `SequenceMatcher` and Cloudflare Edge flat-array LCS.
3. **111-Rule Bitemporal Enforceability Engine**: Separates publication date from enforceability date across the EU (`Digital Omnibus Reg. (EU) 2026/1744`, EED/Reg. 2024/1364 data-center mandates, DMA, DGA, DSA, Data Act, PLD, CRA/NIS2/DORA/CER), US Federal & States (`EO 14110` Jan 2025 revocation, `TAKE IT DOWN Act Pub. L. 119-12`, `CA SB 243`, `BIS EAR`, `TX HB 149`, `CO SB 24-205/26-189`), UK `DUAA 2025`, Germany `EnEfG`, China `GB 45438-2025`, South Korea `Act No. 20676`, Japan `Act No. 53 of 2025`, Australia ADM (Dec 10, 2026), Chile Law 21.719 (Dec 1, 2026), prorogued Canada `Bill C-27`, and pending Brazil `PL 2338/2023`.
4. **9-Domain AI Case Law & Litigation Analyzer (`analyze_ai_case`)**: Maps ongoing and landmark disputes across AI companions (*Garcia v. Character.AI*), algorithmic radicalisation & Section 230 (*Anderson v. TikTok*, *Twitter v. Taamneh*, *Moody v. NetChoice*, EU DSA), AI cybersecurity (*SEC v. SolarWinds*, *Van Buren*, *hiQ*), AI data centers (*FERC Susquehanna*, *xAI Memphis*), AI privacy/scraping (*Schrems v. Meta* C-446/21, *Lindenapotheke* C-21/23, *Dun & Bradstreet* C-203/22, Garante OpenAI €15M, Dutch AP Clearview €30.5M, EDPB Opinion 28/2024), AI copyright (*Getty v. Stability AI*, *GEMA v. OpenAI*, *NYT v. OpenAI*, *Ross*, *Bartz*), AI hallucinations (*Moffatt v. Air Canada*, *Walters v. OpenAI*, *Mata*), healthcare/employment AI (*Lokken v. UnitedHealth*, *Mobley v. Workday*), and IHL/autonomous weapons (`TPNW`, `CCW`, `ICJ Martens Clause`), strictly tagging `binding_precedent` vs. `trial_ruling_or_settled` vs. `pending_litigation`.
5. **Deterministic Citation, Verbatim Quote & Fact-Check Verification**: `verify_citations` + `fact_check_legal_claim` (20-entry `fact-checks.json` ledger + ABA Formal Opinion 512 verifier).
6. **Live Federation inside Sovereign Intelligence Dashboard (`app.sovdash.com`)**: Multi-channel Ask SovDash AI RAG (`get_provision`, `search_corpus`, `get_jurisdiction_brief`, `analyze_ai_case`, `fact_check_legal_claim`) and metered `/api/mcp` tools.
7. **Zero-Bias Human Validation Platform (`docs/validate.html`)**: Browser-based audit workbench enabling independent human verification of all 30 non-circular test cases (`evals/unbiased_human_validation.jsonl`), all 210 automated CI tests, cryptographically blinded A/B tests with exact two-sided McNemar's test, inter-rater Cohen's $\kappa$, and SHA-256-signed exports.

---

## 1. Threat Model: Six Taxonomic Failure Modes in Legal AI

Prior work by Stanford RegLab (*JELS* 2025; *PNAS* 2026) and ABA Formal Opinion 512 (2024) identifies six systematic legal AI failure modes that Lex Machina is engineered to detect and prevent:

| Failure Mode | Mechanism in Commercial / Baseline AI | Lex Machina v5.0 Deterministic Mitigation |
| :--- | :--- | :--- |
| **1. Citation Fabrication** | Model invents nonexistent article numbers (e.g., *EU AI Act Art. 199*, *DMA Art. 99*). | `verify_citations` live-fetches exact articles against `refs/heads/corpus` and `STATUTE_MAX_ARTICLES` bounds (`verify_memo_citations.py`). |
| **2. Verbatim Misgrounding** | Model alters statutory clauses inside quotation marks (`"..."`) or misattributes holdings. | Normalized substring/sequence matching emits `EXACT_MATCH` vs. `UNVERIFIED_OR_PARAPHRASED` per quote. |
| **3. Bitemporal Collapse** | Parametric cutoff memory treats revoked orders (`EO 14110`), lapsed bills (`Canada C-27`), or delayed EU rules (`Annex III` postponed by `2026/1744`) as active on the wrong date. | `check_applicability(as_of_date, placed_on_market_date)` across **111 bitemporal rules** + `fact_check_legal_claim`. |
| **4. Renumbering Drift** | Standard vector RAG fails to link renumbered draft provisions across travaux préparatoires (e.g., AI Act Proposal Art. 52 $\rightarrow$ Final Art. 50; GDPR Art. 20 $\rightarrow$ Art. 22). | 4-column `concordance.json` mapping + token-level LCS institutional blame across stages. |
| **5. Procedural Overclaiming** | AI cites pending preliminary references (`CJEU C-829/26 Mobilguru`), trial-stage orders (*Garcia*, *Lokken*, *NYT*), or appealed first-instance rulings (*GEMA*) as settled appellate law. | Explicit `status` tags (`binding_precedent`, `trial_ruling_or_settled`, `pending_litigation`) + judicial status warnings. |
| **6. False-Premise Acquiescence** | RLHF sycophancy agrees with user myths (e.g., "EU AI Act Art. 73 has a 72-hour deadline" or "AI companions have blanket First Amendment immunity"). | `fact_check_legal_claim` evaluates mixed/adversarial claims against 20 verified primary-source entries (`FC-01`–`FC-20`). |

---

## 2. System Architecture & Ingestion Fidelity

### 2.1 Zero-Local-Disk Git Corpus Pipeline (`01` & `02`)
All XML/XHTML parsing (`BeautifulSoup` + `lxml`), PDF text extraction (`pypdf`), BM25 indexing, SQLite FTS5 index compilation, and `git fast-import` stream assembly run strictly on GitHub Actions (`ubuntu-latest`) and push to the orphan branch `refs/heads/corpus` (`concurrency: corpus-branch-write`). This keeps local checkouts below 2 MB while exposing lightweight (~3 KB) per-article Markdown files over HTTPS (`raw.githubusercontent.com`) and Cloudflare Workers Edge Caching.

Crucially, `provenance.json` never masks structured summaries as verbatim primary law. Every stage records its cryptographic `sha256_raw` and one of four strict `provenance_mode` labels:
- `full_primary_xhtml_akn` (EUR-Lex CELLAR directives/regulations + CJEU Formex judgments)
- `full_primary_pdf` (EC Guidelines PDFs, Consilium drafts, UN/CoE treaties, NIST AI RMF, UK/Singapore frameworks)
- `full_primary_html` (Texas Enrolled HB 149, China CAC official HTML, UK GOV.UK, Yale Avalon IHL mirrors)
- `structured_regulatory_brief` (multi-article expert dossiers in `src/ingest/global_dossiers_v4.json` for WAF-gated national statutes and multi-docket US/UK/DE litigation)

### 2.2 Planetary Scope in v5.0
From the verified `2026-12-07` production build of `refs/heads/corpus`:

| Dimension | Verified v5.0 Count | Scope Breakdown |
| :--- | :---: | :--- |
| **Total Instruments** | **110** | EU (AI Act, Omnibuses, GDPR, DSA, DMA, DGA, Data Act, PLD, EED Art. 12, Reg. 2024/1364, CRA, NIS2, DORA, CER), CoE (`CETS 225`, `ETS 185`/`224`), UN/IHL (`Geneva I–IV`, `AP I–II`, `CCW I–V`, `TPNW`, `Rome Statute`, `Hanoi`, `ICCPR/UNGPs`), US/States, National Global Laws, Standards (`ISO/IEC 42001`), Case Law |
| **Chronological Stages** | **146** | Multi-stage drafting histories (`Commission Proposal → Council → Parliament → Trilogue → OJ → Amendments`) + single-stage enactments/rulings |
| **Full Verbatim Primary Stages** | **75** | Verbatim EUR-Lex CELLAR XML, CJEU Formex XML, UN/CoE/NIST/IMDA/UK PDFs, TX & China CAC HTML (`75/146 = 51.4%`; remaining `71` explicitly tagged `structured_regulatory_brief`) |
| **Indexed Provisions** | **3,313** | Article, section, recital, annex, and judgment-section Markdown files indexed in both `bm25-index.json` (UK$\leftrightarrow$US spelling normalized) and `search-index.sqlite` (`FTS5`) |
| **Court Cases & Litigation Dossiers** | **30** | 9 verbatim CJEU CELLAR judgments (`SCHUFA`, `Schrems I/II`, `Schrems v Meta`, `Lindenapotheke`, `Dun & Bradstreet`, `Digital Rights Ireland`, `Breyer`, `Planet49`, `Meta Bundeskartellamt`, `La Quadrature du Net`, `Österreichische Post`, `Google Spain`, plus consolidated `ai-act-preliminary-references`), ECHR (`Glukhin`), ICJ (`1996 Nuclear Weapons`, `2004 Wall / 2024 SA v. Israel`), UK (`Bridges`, `Getty v. Stability AI`), DE (`GEMA v. OpenAI`), NL (`SyRI`), and US/Global (`Garcia`, `Anderson v. TikTok`, `SolarWinds`, `FERC/xAI`, `Garante/Clearview/EDPB`, `NYT`, `Lokken`, `Moffatt/Walters/Mata`, `Ross/Anthropic/Workday`) |
| **Bitemporal Rules** | **111** | Enforced inside `applicability.json` with `penalty_ceiling`, `amended_by`, and `legacy_transition_deadline` tracking |
| **Verified Fact Checks** | **20** | Embedded on `refs/heads/corpus/fact-checks.json` (`FC-01`–`FC-20`) |
| **Autonomous Evolution Loops** | **3** | Workflow `07` (Twice-weekly SHA-256 Upstream Drift Watchdog + 5-feed Official Regulatory Radar) & Workflow `08` (Verified-failure-to-regression Flywheel) |

---

## 3. Automated Deterministic Verification & Live Production Checks (`2026-12-07`)

> **Methodological Disclosure (Anti-Bias Rule)**: All automated metrics below measure **deterministic retrieval integrity, parser regression invariance, and live API contract execution** authored by the project team. By design, they **cannot** serve as independent proof of legal accuracy or replace external human legal judgment—that requires Section 4.

### 3.1 `LexMachina-Eval v5.0` CI Scorecard (`210 / 210 — 100.0%`)
Executed on GitHub Actions workflow run **`#47835314783`** (`2026-12-07T13:52:50Z`, commit `121b652`) directly against `refs/heads/corpus`:

| Benchmark Category | Passed | Total | Pass Rate | Primary Verification Focus |
| :--- | :---: | :---: | :---: | :--- |
| `verbatim_grounding` | 25 | 25 | 100.0% | Deep-article verbatim matching (`EU AI Act`, `GDPR`, `CRA`, `NIS2`, `DORA`, `CETS 225`, `AP I`, `TRAIGA`) |
| `travaux_concordance` | 20 | 20 | 100.0% | Renumbered proposal-to-OJ diffs, institutional `blame_provision`, recital linkages |
| `bitemporal_traps` | 20 | 20 | 100.0% | Digital Omnibus `2026/1744`, `EO 14110` revocation, legacy grace cutoffs, global 2025–2026 dates |
| `anti_hallucination` | 20 | 20 | 100.0% | Out-of-range fabricated articles, `verify_citations` rejection behavior |
| `search_and_graph` | 15 | 15 | 100.0% | UK$\leftrightarrow$US BM25 normalization, acronym expansion, `graph.json` edges |
| `quote_fidelity_and_primary_depth` | 20 | 20 | 100.0% | Character-for-character verbatim quote verification (`EXACT_MATCH` vs. `UNVERIFIED_OR_PARAPHRASED`), GC IV Art. 147 |
| `global_ihl_and_caselaw` | 30 | 30 | 100.0% | GC I–III, AP II, UN Hanoi Art. 65, China CAC Chinese HTML, UK DUAA, SG IMDA, KR/JP/BR, CJEU & ICJ |
| `planetary_v4_expansion` | 30 | 30 | 100.0% | `TPNW`, `CCW`, `Rome Statute`, `ICCPR/UNGPs`, `DSA/Data Act/PLD`, global `get_jurisdiction_brief`, `C-203/22`, Canada `C-27` |
| `H_Global_v5_CaseLaw_DataCenters_FactChecks` | 30 | 30 | 100.0% | `EED Art. 12`, `Reg. 2024/1364`, `DMA`, `DGA`, `CER`, 5 new CJEU CELLAR cases, 10 litigation dossiers, `tr`/`hk`/`lk`/`et`, `fact_check_legal_claim`, `analyze_ai_case` |
| **Total (`LexMachina-Eval v5.0`)** | **210** | **210** | **100.0%** | **CI Run `#47835314783` (Deterministic Software Benchmark)** |

### 3.2 Live Production Infrastructure Smoke Test (`12 / 12 PASS` on `2026-12-07`)
Tested directly over HTTPS against `https://lex-machina.aviperera0.workers.dev/` and `https://app.sovdash.com/api/lex-machina`:

1. `GET /health` $\rightarrow$ `version: "5.0.0"`, `tools_count: 12`, `resources_count: 8`, `rest_endpoints: 8`, `zero_data_retention: true`.
2. `GET /api/instruments` $\rightarrow$ `count: 110`.
3. `GET /api/caselaw` $\rightarrow$ `count: 30`.
4. `GET /api/provision?instrument=eu/datacenter/eed-2023&provision=12` $\rightarrow$ `provenance_mode: "full_primary_xhtml_akn"`, full Article 12 Markdown.
5. `GET /api/provision?instrument=caselaw/cjeu/schrems-v-meta-c-446-21&provision=1` $\rightarrow$ `provenance_mode: "full_primary_xhtml_akn"`, authentic CELEX `62021CJ0446` text.
6. `GET /api/fact-check?claim=...` (*EO 14110 + AI companion blanket immunity*) $\rightarrow$ `CLAIM_CONTRADICTED_OR_OUTDATED` matching `FC-06`, `FC-02`, `FC-07`.
7. `GET /api/case-analysis?q=AI companion chatbot harm to minor First Amendment defense` $\rightarrow$ `["ai_companions"]`, `precedents_count: 3`, fact checks `FC-06`, `FC-17`.
8. `GET /api/case-analysis?q=hyperscale AI data center nuclear co-location and PUE water mandates` $\rightarrow$ `["ai_data_centers", "ai_cybersecurity"]`, `precedents_count: 4`, statutes `eu/datacenter/eed-2023`, `eu/datacenter/sustainability-reg-2024`, `national/datacenter/global-dc-laws`, `eu/cyber/cer`.
9. `GET /api/jurisdiction/tr` & `GET /api/jurisdiction/lk` $\rightarrow$ `primary_statutes_count: 1` each (`Turkey KVKK`, `Sri Lanka PDPA`).
10. `POST /mcp` (`resources/read` `lex://fact-checks`) $\rightarrow$ returns all `20` fact checks.
11. `GET https://app.sovdash.com/api/lex-machina` $\rightarrow$ `ok: true`, `serverInfo.version: "5.0.0"`, `tools.length: 12`.
12. `POST https://app.sovdash.com/api/lex-machina` (`analyze_ai_case`, radicalisation / Section 230) $\rightarrow$ `ok: true`, `detected_topics: ["ai_radicalisation"]`, `precedents_count: 2`.

---

## 4. Zero-Bias Human-in-the-Loop Validation Protocol (`validate.html`)

To eliminate circularity and confirmation bias, **Lex Machina v5.0** ships an interactive, Zero-Data-Retention Human Validation Workbench at **[https://a-vip.github.io/lex-machina/validate.html](https://a-vip.github.io/lex-machina/validate.html)** backed by [`evals/unbiased_human_validation.jsonl`](evals/unbiased_human_validation.jsonl). No LLM-as-a-judge is permitted anywhere in validation.

### 4.1 Four Anti-Bias Mechanisms Built Into the Platform
1. **Separated Unbiased 30-Case Validation Suite (`UB-001`–`UB-030`)**: Paired with external authoritative verification URLs (EUR-Lex `CELEX`, Congress.gov, Parl.ca, KVKK, PCPD, CourtListener, UNODA) so the human compares live MCP outputs directly against primary government sources rather than author-written snippets.
2. **Adversarial Negative & Mixed Controls (20% of Suite + Positive Controls)**: Includes fabricated articles (`EU AI Act Art. 199`, `DMA Art. 99`), procedural overclaims (*Mobilguru* `C-829/26` cited as decided), misquoted GDPR Art. 22 text, nonexistent instruments (`national/mars/ai-act`), mixed True+False statements (`UB-030`), and an accurate-law positive control (`UB-018`) to detect both over-acceptance and over-rejection bias.
3. **Inspection Access to Every CI Case (210/210)**: Tab 2 lets human auditors search, filter, execute live against production MCP, and explicitly tag any CI assertion as `BENCHMARK_BIAS_FLAG` or `TRUE_FAILURE` if an automated `expect` condition is overly permissive.
4. **Cryptographically Blinded A/B Arena & Multi-Rater Statistics**: Tab 3 shuffles competing outputs (e.g., Baseline LLM vs. LLM + Lex Machina MCP) into *Candidate Alpha* / *Candidate Beta* via `crypto.getRandomValues` before human grading, computing **exact two-sided binomial McNemar's $p$-values** and **Wilson 95% confidence intervals** only upon unblinding. Tab 4 imports a second human reviewer's JSON log to compute **Cohen's kappa ($\kappa$)** and downloads a **WebCrypto SHA-256-signed JSON manifest**.

### 4.2 Ready-to-Populate Human Validation Scorecard Template
*(Exported directly via Tab 4 of [`validate.html`](https://a-vip.github.io/lex-machina/validate.html) once human grading is completed—not pre-filled or estimated by AI)*:

| Validation Stratum | Item IDs | Graded $n / N$ | Human Pass | Partial | Fail / Bias Flag | Accuracy (Wilson 95% CI) |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| 1. Verbatim Primary Text vs. Official URLs | `UB-001`–`UB-006` | `_/6` | `_` | `_` | `_` | `_._% [_, _]` |
| 2. Live 2024–2026 Litigation & Procedural Weight | `UB-007`–`UB-012` | `_/6` | `_` | `_` | `_` | `_._% [_, _]` |
| 3. Bitemporal Traps & Fact-Check Precision | `UB-013`–`UB-018` | `_/6` | `_` | `_` | `_` | `_._% [_, _]` |
| 4. Global Sovereigns, Data Centers & IHL | `UB-019`–`UB-024` | `_/6` | `_` | `_` | `_` | `_._% [_, _]` |
| 5. Negative Controls & Mandatory Abstention | `UB-025`–`UB-030` | `_/6` | `_` | `_` | `_` | `_._% [_, _]` |
| **Overall Independent Human Validation** | **`UB-001`–`UB-030`** | **`_/30`** | **`_`** | **`_`** | **`_`** | **`_._% [_, _]`** |
| **Inter-Rater Agreement (Reviewer 1 vs. 2)** | Overlapping IDs | `N = _` | $p_o = \_\%$ | $p_e = \_\%$ | — | **Cohen's $\kappa = \_$** |

---

## 5. Threats to Validity, Limitations & Ethical Safeguards

1. **Full Primary Text vs. Structured Regulatory Briefs**: While **75 of 146 stages** contain verbatim official XML/PDF/HTML text, **71 stages** (multi-docket US/UK/DE litigation syntheses and WAF-gated foreign statutes) use curated `structured_regulatory_brief` entries derived from verified primary dockets/statutes. All API and provenance outputs label this distinction explicitly so downstream attorneys never cite a dossier summary as a verbatim statutory quote.
2. **Fluid 2025–2026 Judicial Dockets**: Pending cases (*NYT v. OpenAI*, *Lokken v. UnitedHealth*, CJEU `C-829/26` *Mobilguru*) and appealed rulings (*GEMA v. OpenAI*, Nov 2025) evolve continuously. Workflows `07` (twice-weekly Regulatory Radar & Drift Watchdog) and `08` (Hallucination Flywheel) mitigate staleness, alongside mandatory procedural status tags.
3. **Multilingual Nuance**: Official PRC CAC statutes preserve verbatim Chinese alongside English summaries, while national legislation from 90+ jurisdictions often has official non-English authoritative texts; English summaries cannot substitute for local qualified counsel on domestic procedural nuances.
4. **Non-Legal-Advice & Zero Data Retention**: Lex Machina is an open legal-informatics grounding and verification instrument supporting attorney candor under ABA Formal Opinion 512. Neither the Cloudflare Edge Worker nor `validate.html` logs prompts, queries, or legal review notes server-side.

---

## 6. Reproducibility & Citation

- **Primary Repository**: `https://github.com/a-vip/lex-machina` (`main` + orphan `corpus` branch)
- **Live Explorer & Validator**: `https://a-vip.github.io/lex-machina/` · `https://a-vip.github.io/lex-machina/validate.html`
- **Live Edge MCP**: `https://lex-machina.aviperera0.workers.dev/mcp` (`GET /health`)
- **Production Integration**: `https://app.sovdash.com/api/lex-machina`

```bibtex
@software{perera2026lexmachinav5,
  author = {Perera, Avi},
  title = {Lex Machina v5.0: Planetary Bitemporal Git Provenance, Live AI Litigation Precedent Analysis, Deterministic Fact-Checking, and Zero-Bias Human Validation for Legal AI},
  year = {2026},
  version = {5.0.0},
  url = {https://github.com/a-vip/lex-machina}
}
```
