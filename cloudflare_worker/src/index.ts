/**
 * Lex Machina v8.0 — Zero-Dependency Stateless Remote Streamable HTTP Edge MCP Server
 * for Cloudflare Workers (14 Tools, 12 Resources, 12 REST Endpoints, BM25F + Query
 * Decomposition + Explainable RRF + Claim-Level Verification + Trust Calibration).
 *
 * Deployed purely via GitHub Actions (zero local node_modules!).
 * Serves `POST /mcp` (MCP JSON-RPC 2.0 Streamable HTTP) and `GET /health` globally
 * with Cloudflare Edge Caching over `raw.githubusercontent.com/a-vip/lex-machina/corpus`
 * and strict Zero Data Retention (ZDR: zero prompt or query logging).
 */

export interface Env {
  LEX_MACHINA_REPO?: string;
  LEX_MACHINA_BRANCH?: string;
  ENTERPRISE_API_KEY?: string;
}

const DEFAULT_REPO = "a-vip/lex-machina";
const DEFAULT_BRANCH = "corpus";

interface JsonRpcRequest {
  jsonrpc: "2.0";
  id?: string | number | null;
  method: string;
  params?: Record<string, any>;
}

const READ_ONLY = {
  readOnlyHint: true,
  destructiveHint: false,
  idempotentHint: true,
  openWorldHint: false
};

const TOOLS_SPEC = [
  {
    name: "list_instruments",
    description: "List all 255+ tracked planetary AI, data-center/energy, privacy/data-protection, cyber, full IHL (Geneva I-IV, AP I-II, CCW, TPNW, Rome Statute), global national (106+ jurisdictions), ISO/IEC 42001, and 141 landmark court judgments/litigation dossiers with SHA-256 provenance.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      properties: {
        jurisdiction: { type: "string", description: "Optional filter: eu, coe, un, ihl, national, standards, caselaw" },
        domain: { type: "string", description: "Optional filter: ai, cyber, privacy, ihl, caselaw" },
        country: { type: "string", description: "Optional country name or ISO/SovDash slug (e.g., in, india, vn, us-ca, za, br, ae, eu, gb, un)" }
      }
    }
  },
  {
    name: "get_jurisdiction_brief",
    description: "Retrieve a complete sovereign legal intelligence dossier for ANY country, region, or SovDash jurisdiction slug (e.g. 'in', 'India', 'vn', 'us-ca', 'eu', 'za', 'ae', 'un', 'ihl') in one call: national AI/privacy/cyber laws, live 2026 bitemporal enforceability & penalties, applicable multilateral/IHL/disarmament treaties (CCW, TPNW, Geneva, Rome Statute), binding case law, and top primary text excerpts.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["country_or_slug"],
      properties: {
        country_or_slug: { type: "string", description: "Country name or ISO/SovDash slug (e.g., 'in', 'India', 'vn', 'us-ca', 'za', 'br', 'ae', 'eu', 'gb', 'un', 'ihl')" },
        include_multilateral: { type: "boolean", description: "Include applicable global/regional treaties (default true)" },
        include_caselaw: { type: "boolean", description: "Include relevant judicial precedents (default true)" },
        as_of_date: { type: "string", description: "Optional YYYY-MM-DD bitemporal date (defaults to today UTC)" }
      }
    }
  },
  {
    name: "get_provision",
    description: "Fetch exact normalized Markdown text of an article, recital, annex, or judicial ruling section at a specific date or legislative stage with concordance resolution, SHA-256 provenance, and smart fallback across section formats.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["instrument_path", "provision"],
      properties: {
        instrument_path: { type: "string" },
        provision: { type: "string", description: "Article/section/recital/annex (e.g., '50', 'articles/article-050.md', 'overview')" },
        as_of: { type: "string" }
      }
    }
  },
  {
    name: "diff_provisions",
    description: "Compute a concordance-aware redline diff between two legislative stages (resolving renumbered articles such as EU AI Act Proposal Art. 52 -> Final Art. 50).",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["instrument_path", "provision", "stage_a", "stage_b"],
      properties: {
        instrument_path: { type: "string" },
        provision: { type: "string" },
        stage_a: { type: "string" },
        stage_b: { type: "string" }
      }
    }
  },
  {
    name: "blame_provision",
    description: "Token- and clause-level institutional git blame across chronological legislative drafts (concordance-resolved), computing institutional authorship share percentages.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["instrument_path", "provision"],
      properties: {
        instrument_path: { type: "string" },
        provision: { type: "string" }
      }
    }
  },
  {
    name: "search_corpus",
    description: "Hybrid BM25F (title/heading 3x, context 2x, body 1x) + Deterministic Multi-Issue Query Decomposition + Graph-Authority RRF legal search with UK<->US spelling normalization, transparent per-result ranking_explanation, and confidence_calibration across all 255+ instruments and 141 landmark court cases.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["query"],
      properties: {
        query: { type: "string" },
        jurisdiction: { type: "string", description: "Optional bucket: eu, coe, un, ihl, national, standards, caselaw" },
        country: { type: "string", description: "Optional country name or ISO slug (e.g., in, vn, us-ca, za, ae, br, eu)" },
        domain: { type: "string", description: "Optional domain: ai, privacy, cyber, ihl, caselaw" },
        limit: { type: "number", description: "Max results (1-40, default 20)" }
      }
    }
  },
  {
    name: "get_citation_graph",
    description: "Return incoming/outgoing cross-references, CJEU/ICJ judicial precedent edges, and Recital-to-Article interpretive links from graph.json.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["instrument_path"],
      properties: {
        instrument_path: { type: "string" }
      }
    }
  },
  {
    name: "check_applicability",
    description: "Bitemporal enforceability check accounting for EU Digital Omnibus Regulation (EU) 2026/1744, EO 14110 revocation, legacy grace cutoffs, CRA, Texas TRAIGA, China 2025 Labeling, South Korea AI Basic Act, Japan AI Promotion Act, UK DUAA 2025, and Brazil PL 2338.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["instrument_path"],
      properties: {
        instrument_path: { type: "string" },
        provision: { type: "string" },
        as_of_date: { type: "string" },
        placed_on_market_date: { type: "string" }
      }
    }
  },
  {
    name: "verify_citations",
    description: "Deterministic Stanford-RegLab-grade ABA Formal Opinion 512 anti-hallucination verifier checking compound statutory references, verbatim quoted strings, 2025-2026 case-law traps (Ross, Bartz, Raw Story), atomic sentence-level claim_level_audit, and calibrated selective abstention.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["draft_text"],
      properties: {
        draft_text: { type: "string" },
        as_of_date: { type: "string" }
      }
    }
  },
  {
    name: "get_provenance_audit",
    description: "Return SHA-256 primary-source provenance manifest and official ELI/CELEX permalinks.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      properties: {
        instrument_path: { type: "string" }
      }
    }
  },
  {
    name: "fact_check_legal_claim",
    description: "Deterministic primary-source legal fact-checker combining ABA Formal Opinion 512 citation/quote auditing with the 28-entry verified legal fact-check ledger (fact-checks.json), word-boundary safety, and confidence_calibration.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["claim"],
      properties: {
        claim: { type: "string", description: "Legal claim, myth, or statement to fact-check against primary law and verified precedents" },
        as_of_date: { type: "string", description: "Optional YYYY-MM-DD bitemporal date (defaults to today UTC)" }
      }
    }
  },
  {
    name: "analyze_ai_case",
    description: "Structured AI litigation & precedent analyzer for ongoing or new legal disputes (AI companions, algorithmic radicalisation/s.230, AI cybersecurity, AI data centers/grid/water, AI privacy/scraping, AI copyright, AI hallucination liability, AI healthcare/hiring, and autonomous weapons/IHL). Returns controlling vs. persuasive/pending cases with live primary excerpts, governing statutes, penalties, and relevant fact checks.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["issue_or_scenario"],
      properties: {
        issue_or_scenario: { type: "string", description: "Fact pattern, legal dispute, or ongoing AI case scenario to analyze" },
        topic: { type: "string", description: "Optional domain playbook: ai_companions, ai_radicalisation, ai_cybersecurity, ai_data_centers, ai_privacy_scraping, ai_copyright, ai_hallucination_liability, ai_healthcare_employment, ai_weapons_ihl" },
        jurisdiction: { type: "string", description: "Optional country or region filter (e.g., us, eu, gb, de, ca, global)" }
      }
    }
  },
  {
    name: "get_policy_tracker_status",
    description: "Query all 670+ continuously synced Global AI Policy Tracker regulations across 106 countries (in_effect, passed, policy, proposed, revoked_or_lapsed), reconciled bitemporally against verified fact checks (EO 14110, Bill C-27, PL 2338, Digital Omnibus 2026/1744) with official authority scores.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      properties: {
        country: { type: "string", description: "Optional country name or ISO code (e.g., 'United States', 'us', 'Indonesia', 'id', 'Brazil', 'br')" },
        status: { type: "string", description: "Optional status filter: in_effect, passed, policy, proposed, revoked_or_lapsed" },
        legal_force: { type: "string", description: "Optional substring filter on legal_force (e.g., 'Law / Statute', 'Executive Order', 'Strategy')" },
        query: { type: "string", description: "Optional keyword search across title, description, and sub-jurisdiction" },
        limit: { type: "number", description: "Max entries returned (1-50, default 20)" }
      }
    }
  },
  {
    name: "compare_jurisdictions",
    description: "Deterministic side-by-side comparative AI law matrix across 2 to 6 countries or SovDash slugs (e.g., ['eu', 'us-ca', 'us-ny', 'kr', 'vn', 'it']). Returns primary statutes, effective dates, penalty ceilings, policy tracker counts, landmark cases, multilateral treaties, and optional topic highlights.",
    annotations: READ_ONLY,
    inputSchema: {
      type: "object",
      required: ["jurisdictions"],
      properties: {
        jurisdictions: { description: "Array of 2-6 country names/ISO slugs or comma-separated string (e.g. 'eu,us-ca,us-ny,kr')" },
        topic: { type: "string", description: "Optional focus topic: frontier_compute, copyright, deepfakes, data_centers, companions, ihl" },
        as_of_date: { type: "string", description: "Optional YYYY-MM-DD bitemporal date" }
      }
    }
  }
];

const PROMPTS_SPEC = [
  {
    name: "audit_ai_system",
    description: "Partner-level FIRAC EU AI Act + Digital Omnibus 2026/1744 compliance audit workflow",
    arguments: [
      { name: "system_description", description: "Technical description of the AI system", required: true },
      { name: "deployment_date", description: "ISO YYYY-MM-DD assessment date", required: false }
    ]
  },
  {
    name: "travaux_redline",
    description: "CJEU teleological interpretation & concordance-aware institutional blame workflow",
    arguments: [
      { name: "instrument_path", description: "e.g., eu/ai-act or eu/gdpr", required: true },
      { name: "provision", description: "e.g., articles/article-050.md", required: true }
    ]
  },
  {
    name: "article_36_review",
    description: "Additional Protocol I Article 36, ICJ Nuclear Weapons Opinion & UN CCW LAWS military AI legal weapons review",
    arguments: [
      { name: "weapons_system_description", description: "Operational profile of the autonomous system", required: true }
    ]
  },
  {
    name: "cjeu_precedent_brief",
    description: "Binding CJEU AI/Privacy/Cyber jurisprudence synthesis (SCHUFA, Schrems II, Meta, La Quadrature du Net)",
    arguments: [
      { name: "legal_issue", description: "Legal question to analyze against binding CJEU holdings", required: true }
    ]
  }
];

const LEGAL_SYNONYMS: Record<string, string[]> = {
  fria: ["fundamental", "rights", "impact", "assessment"],
  dpia: ["data", "protection", "impact", "assessment"],
  rbi: ["remote", "biometric", "identification"],
  gpai: ["general", "purpose", "model"],
  laws: ["lethal", "autonomous", "weapons", "ccw"],
  ccw: ["certain", "conventional", "weapons", "protocol", "blinding", "laws"],
  tpnw: ["prohibition", "nuclear", "weapons", "treaty", "2017", "disarmament"],
  nuclear: ["tpnw", "prohibition", "weapons", "icj", "martens", "nc3"],
  rome: ["icc", "war", "crimes", "command", "responsibility", "statute"],
  iccpr: ["civil", "political", "rights", "privacy", "article", "17"],
  ungp: ["guiding", "principles", "business", "human", "rights", "due", "diligence"],
  ungps: ["guiding", "principles", "business", "human", "rights", "hrdd"],
  cra: ["cyber", "resilience"],
  nis2: ["network", "information", "security"],
  dora: ["digital", "operational", "resilience"],
  dsa: ["digital", "services", "act", "vlop", "recommender", "2022"],
  pld: ["product", "liability", "directive", "software", "defect", "2024"],
  traiga: ["texas", "responsible", "governance"],
  omnibus: ["2026", "1744", "postponed"],
  schufa: ["automated", "decision", "scoring", "article", "22", "634"],
  schrems: ["transfer", "adequacy", "surveillance", "standard", "contractual"],
  bradstreet: ["explainability", "logic", "trade", "secret", "15", "203"],
  planet49: ["consent", "cookie", "tracking", "673"],
  mobilguru: ["829", "preliminary", "reference", "2024", "1689"],
  glukhin: ["facial", "recognition", "echr", "protest", "biometric"],
  bridges: ["facial", "recognition", "police", "equality", "dpia"],
  syri: ["welfare", "fraud", "profiling", "netherlands", "echr"],
  ross: ["thomson", "reuters", "fair", "use", "headnotes", "copyright"],
  anthropic: ["bartz", "fair", "use", "transformative", "books", "copyright"],
  thaler: ["perlmutter", "human", "authorship", "copyright"],
  workday: ["mobley", "hiring", "employment", "discrimination", "vendor"],
  clearview: ["bipa", "biometric", "facial", "scraping", "illinois"],
  cjeu: ["court", "justice", "preliminary", "ruling", "operative"],
  icj: ["international", "court", "justice", "martens", "intransgressible", "genocide"],
  echr: ["european", "court", "human", "rights", "article", "8"],
  duaa: ["data", "use", "access", "2025", "automated"],
  osa: ["online", "safety", "act", "ofcom", "deepfake"],
  imda: ["singapore", "agentic", "governance", "framework"],
  iso42001: ["42001", "management", "system", "aims"],
  dpdp: ["india", "digital", "personal", "data", "protection", "meity"],
  popia: ["south", "africa", "section", "71", "automated"],
  ndpa: ["nigeria", "data", "protection", "section", "37", "gaid"],
  lgpd: ["brazil", "anpd", "article", "20", "automated"],
  pipl: ["china", "personal", "information", "article", "24", "cac"],
  pipa: ["korea", "personal", "information", "article", "37"],
  appi: ["japan", "personal", "information", "ppc"],
  fadp: ["switzerland", "swiss", "article", "21", "fdpic"],
  pdpa: ["personal", "data", "protection", "act", "singapore", "malaysia", "thailand"],
  pdpl: ["personal", "data", "protection", "law", "uae", "saudi", "sdaia", "difc"],
  ccpa: ["california", "cpra", "cppa", "admt", "privacy"],
  cpra: ["california", "ccpa", "cppa", "admt", "privacy"],
  bipa: ["illinois", "biometric", "740", "ilcs", "clearview"],
  pipeda: ["canada", "quebec", "law", "25", "aida", "c27"],
  aida: ["canada", "c27", "prorogued", "died", "quebec"],
  malabo: ["african", "union", "cyber", "data", "protection", "continental"],
  oecd: ["principles", "2024", "unesco", "hiroshima", "asean"],
  asean: ["southeast", "asia", "generative", "guide", "governance"],
  garcia: ["character", "companion", "chatbot", "suicide", "first", "amendment"],
  character: ["garcia", "companion", "chatbot", "minor", "liability"],
  companion: ["garcia", "character", "chatbot", "sb243", "suicide", "disclosure"],
  companions: ["garcia", "character", "chatbot", "sb243", "minor"],
  radicalisation: ["tiktok", "anderson", "taamneh", "section", "230", "dsa", "recommender"],
  radicalization: ["tiktok", "anderson", "taamneh", "section", "230", "dsa", "recommender"],
  tiktok: ["anderson", "section", "230", "recommender", "feed"],
  anderson: ["tiktok", "section", "230", "algorithmic", "curation"],
  taamneh: ["twitter", "gonzalez", "terrorism", "aiding", "abetting"],
  netchoice: ["moody", "editorial", "first", "amendment", "curation"],
  solarwinds: ["sec", "accounting", "controls", "security", "statement", "cyber"],
  vanburen: ["cfaa", "authorized", "access", "gates"],
  hiq: ["linkedin", "scraping", "cfaa", "public"],
  ferc: ["susquehanna", "talen", "nuclear", "aws", "colocation", "grid"],
  susquehanna: ["ferc", "talen", "nuclear", "aws", "datacenter"],
  enefg: ["germany", "pue", "waste", "heat", "erf", "datacenter"],
  eed: ["2023", "1791", "article", "12", "datacenter", "500"],
  datacenter: ["eed", "1364", "enefg", "ferc", "pue", "xai", "memphis", "grid", "water"],
  datacenters: ["eed", "1364", "enefg", "ferc", "pue", "xai", "memphis", "grid"],
  xai: ["colossus", "memphis", "clean", "air", "turbine", "datacenter"],
  memphis: ["xai", "colossus", "clean", "air", "turbine"],
  garante: ["openai", "italy", "15", "chatgpt", "gdpr"],
  edpb: ["opinion", "28", "2024", "anonymity", "scraping", "ai"],
  getty: ["stability", "ewhc", "2863", "weights", "watermark", "trademark"],
  stability: ["getty", "ewhc", "2863", "weights", "diffusion"],
  gema: ["openai", "munich", "lyrics", "memorization", "tdm", "urhg"],
  nyt: ["new", "york", "times", "openai", "microsoft", "memorization", "copyright"],
  lokken: ["unitedhealth", "nh", "predict", "medicare", "denial", "healthcare"],
  unitedhealth: ["lokken", "nh", "predict", "medicare", "denial"],
  moffatt: ["air", "canada", "chatbot", "hallucination", "misrepresentation"],
  walters: ["openai", "defamation", "hallucination", "disclaimer"],
  mata: ["avianca", "sanctions", "hallucination", "park", "kim"],
  sb243: ["california", "companion", "chatbot", "suicide", "disclosure"],
  elvis: ["tennessee", "voice", "cloning", "deepfake"],
  bis: ["export", "controls", "ear", "3a090", "4a090", "chips"],
  dma: ["digital", "markets", "act", "gatekeeper", "2022", "1925"],
  dga: ["data", "governance", "act", "intermediation", "2022", "868"],
  cer: ["critical", "entities", "resilience", "2022", "2557", "physical"],
  kvkk: ["turkey", "6698", "7499", "scc", "transfer"],
  pdpo: ["hong", "kong", "pcpd", "486", "dpp"],
  pcpd: ["hong", "kong", "pdpo", "ai", "framework"],
  lindenapotheke: ["competitor", "standing", "health", "data", "article", "9"],
  breyer: ["dynamic", "ip", "address", "personal", "data"],
  hallucination: ["moffatt", "walters", "mata", "avianca", "chatbot", "sanctions"],
  deepfake: ["take", "it", "down", "119", "12", "ncii", "denmark", "elvis", "likeness", "voice"],
  raise: ["new", "york", "dfs", "frontier", "10", "26", "72", "2027"],
  sb53: ["california", "tfaia", "frontier", "whistleblower"],
  kadrey: ["meta", "llama", "market", "dilution", "chhabria"],
  ani: ["delhi", "openai", "fair", "dealing", "public", "interest"],
  rawstory: ["alternet", "dmca", "1202", "cmi", "standing", "openai"],
  suno: ["udio", "music", "sound", "recording", "warner"],
  udio: ["suno", "music", "sound", "recording"],
  beijing: ["internet", "court", "zhou", "voice", "cloning", "personality"],
  italy: ["132", "2025", "agid", "acn", "legge"],
  vietnam: ["134", "2025", "71", "qh15", "dti"],
  peru: ["115", "2025", "31814", "32314", "pcm"],
  taiwan: ["basic", "act", "moda", "nstc", "2026"],
  denmark: ["deepfake", "likeness", "voice", "copyright", "neighboring"]
};

const COUNTRY_NAME_TO_CODE: Record<string, string> = {
  "european union": "eu", "europe": "eu", "united kingdom": "gb", "uk": "gb", "britain": "gb", "england": "gb",
  "united states": "us", "usa": "us", "america": "us", "california": "us-ca", "texas": "us-tx", "colorado": "us-co", "new york": "us-ny",
  "south korea": "kr", "korea": "kr", "china": "cn", "prc": "cn", "japan": "jp", "singapore": "sg", "taiwan": "tw",
  "india": "in", "canada": "ca", "quebec": "ca", "brazil": "br", "brasil": "br", "switzerland": "ch", "swiss": "ch",
  "united nations": "un", "global": "global", "international": "un", "african union": "au-continent", "africa": "au-continent",
  "estonia": "ee", "austria": "at", "costa rica": "cr", "sweden": "se", "france": "fr", "germany": "de", "australia": "au",
  "israel": "il", "uae": "ae", "united arab emirates": "ae", "dubai": "ae", "difc": "ae", "south africa": "za",
  "kenya": "ke", "nigeria": "ng", "egypt": "eg", "rwanda": "rw", "saudi arabia": "sa", "ksa": "sa",
  "indonesia": "id", "malaysia": "my", "vietnam": "vn", "viet nam": "vn", "philippines": "ph", "chile": "cl",
  "colombia": "co", "mexico": "mx", "ukraine": "ua", "argentina": "ar", "peru": "pe", "netherlands": "nl",
  "spain": "es", "italy": "it", "poland": "pl", "ireland": "ie", "norway": "no", "finland": "fi", "thailand": "th",
  "pakistan": "pk", "kazakhstan": "kz", "uzbekistan": "uz", "new zealand": "nz", "bangladesh": "bd",
  "oman": "om", "qatar": "qa", "morocco": "ma", "ghana": "gh", "council of europe": "coe", "ihl": "ihl", "caselaw": "caselaw",
  "turkey": "tr", "turkiye": "tr", "hong kong": "hk", "sri lanka": "lk", "denmark": "dk", "belgium": "be",
  "czechia": "cz", "czech republic": "cz", "greece": "gr", "portugal": "pt", "luxembourg": "lu", "serbia": "rs",
  "georgia": "ge", "moldova": "md", "bahrain": "bh", "jordan": "jo", "kuwait": "kw", "tunisia": "tn",
  "ethiopia": "et", "uganda": "ug", "tanzania": "tz", "senegal": "sn", "botswana": "bw",
  "uruguay": "uy", "ecuador": "ec", "panama": "pa", "dominican republic": "do", "paraguay": "py"
};

const CASE_PLAYBOOKS: Record<string, { triggers: string[]; cases: string[]; statutes: string[]; fact_checks: string[] }> = {
  ai_companions: {
    triggers: ["companion", "chatbot", "character.ai", "character ai", "garcia", "suicide", "self-harm", "sb 243", "sb243", "emotional", "minor", "teen", "take it down", "deepfake"],
    cases: ["caselaw/us/ai-companions-and-safety", "caselaw/global/ai-hallucination-and-chatbot-liability"],
    statutes: ["national/us/take-it-down-and-companions", "eu/ai-act", "eu/dsa", "national/uk/dpa-and-online-safety"],
    fact_checks: ["FC-06", "FC-17"]
  },
  ai_radicalisation: {
    triggers: ["radicalis", "radicaliz", "extremis", "terror", "section 230", "s.230", "tiktok", "anderson", "taamneh", "gonzalez", "netchoice", "recommender", "amplif", "feed", "mdl 3047"],
    cases: ["caselaw/us/ai-radicalisation-and-section-230", "caselaw/us/ai-companions-and-safety"],
    statutes: ["eu/dsa", "national/uk/dpa-and-online-safety", "eu/ai-act", "un/iccpr-and-ungps"],
    fact_checks: ["FC-07", "FC-06"]
  },
  ai_cybersecurity: {
    triggers: ["cyber", "solarwinds", "sec ", "cfaa", "van buren", "hiq", "breach", "vulnerab", "enisa", "cra", "nis2", "dora", "export control", "bis", "ear", "chip", "cisa", "ransomware", "supply chain"],
    cases: ["caselaw/us/ai-cybersecurity-and-scraping", "caselaw/cjeu/digital-rights-ireland-c-293-12"],
    statutes: ["eu/cyber/cra", "eu/cyber/nis2", "eu/cyber/dora", "eu/cyber/cer", "national/us/bis-ai-export-controls", "coe/budapest-convention", "un/cybercrime-convention"],
    fact_checks: ["FC-15", "FC-05"]
  },
  ai_data_centers: {
    triggers: ["data center", "data centre", "datacenter", "datacentre", "pue", "water", "nuclear", "ferc", "susquehanna", "talen", "xai", "colossus", "memphis", "turbine", "clean air", "enefg", "eed", "1364", "waste heat", "grid", "eirgrid", "zeewolde"],
    cases: ["caselaw/global/ai-datacenter-energy-water-litigation"],
    statutes: ["eu/datacenter/eed-2023", "eu/datacenter/sustainability-reg-2024", "national/datacenter/global-dc-laws", "eu/cyber/cer"],
    fact_checks: ["FC-11", "FC-12"]
  },
  ai_privacy_scraping: {
    triggers: ["privacy", "gdpr", "scrap", "biometric", "facial", "clearview", "garante", "edpb", "schrems", "bradstreet", "schufa", "lindenapotheke", "breyer", "explainab", "trade secret", "profiling", "consent", "cookie", "planet49", "personal data"],
    cases: ["caselaw/eu/ai-data-privacy-enforcement-2024-2026", "caselaw/cjeu/schrems-v-meta-c-446-21", "caselaw/cjeu/dun-bradstreet-c-203-22", "caselaw/cjeu/schufa-c-634-21", "caselaw/cjeu/lindenapotheke-c-21-23", "caselaw/cjeu/breyer-c-582-14", "caselaw/cjeu/schrems-ii-c-311-18"],
    statutes: ["eu/gdpr", "eu/dga", "eu/data-act", "national/us/california-privacy-ai"],
    fact_checks: ["FC-13", "FC-14"]
  },
  ai_copyright: {
    triggers: ["copyright", "fair use", "fair dealing", "getty", "stability", "gema", "nyt", "new york times", "ross", "thomson reuters", "bartz", "anthropic", "kadrey", "ani", "delhi", "raw story", "dmca", "1202", "suno", "udio", "thaler", "memoriz", "lyrics", "watermark", "trademark", "tdm", "training data", "shadow library", "market dilution"],
    cases: ["caselaw/us/thomson-reuters-v-ross-3rd-cir-2026", "caselaw/us/bartz-v-anthropic-settlement-2026", "caselaw/us/kadrey-v-meta-2025-2026", "caselaw/in/ani-media-v-openai-delhi-hc-2026", "caselaw/us/raw-story-v-openai-2nd-cir-2026", "caselaw/us/umg-suno-udio-ai-music-2025-2026", "caselaw/uk/getty-v-stability-ai-2025", "caselaw/de/gema-v-openai-2025", "caselaw/us/nyt-v-openai-2025", "caselaw/cn/beijing-internet-court-ai-2025-2026"],
    statutes: ["eu/ai-act", "eu/gpai-code-of-practice", "national/dk/deepfake-copyright-act", "national/us/california-privacy-ai"],
    fact_checks: ["FC-08", "FC-09", "FC-21", "FC-22", "FC-23", "FC-27"]
  },
  ai_hallucination_liability: {
    triggers: ["hallucinat", "moffatt", "air canada", "walters", "defam", "mata", "avianca", "park v", "sanction", "misrepresent", "fabricat"],
    cases: ["caselaw/global/ai-hallucination-and-chatbot-liability", "caselaw/us/ai-companions-and-safety"],
    statutes: ["eu/product-liability", "eu/ai-act"],
    fact_checks: ["FC-10"]
  },
  ai_healthcare_employment: {
    triggers: ["health", "medicare", "lokken", "unitedhealth", "nh predict", "insur", "denial", "hiring", "employ", "workday", "mobley", "discriminat", "welfare", "syri"],
    cases: ["caselaw/us/lokken-v-unitedhealth-ai-2025", "caselaw/us/ai-copyright-and-liability", "caselaw/cjeu/schufa-c-634-21", "caselaw/nl/njcm-v-netherlands-syri"],
    statutes: ["eu/ai-act", "national/us/state-ai-laws", "national/us/ny-utah-illinois-ai"],
    fact_checks: ["FC-16", "FC-01"]
  },
  ai_weapons_ihl: {
    triggers: ["weapon", "autonomous", "laws", "ihl", "geneva", "tpnw", "nuclear", "ccw", "rome statute", "martens", "military", "targeting", "article 36", "war crime"],
    cases: ["caselaw/icj/nuclear-weapons-1996", "caselaw/icj/ihl-and-genocide-obligations"],
    statutes: ["ihl/geneva-conventions", "ihl/ccw-convention", "un/ccw-laws", "ihl/tpnw", "ihl/rome-statute", "national/us/dod-3000-09"],
    fact_checks: ["FC-18"]
  }
};

function resolveCountryCode(raw: string): string {
  const s = String(raw || "").trim().toLowerCase();
  return COUNTRY_NAME_TO_CODE[s] || s;
}

async function fetchCorpusText(env: Env, relPath: string): Promise<string | null> {
  const repo = env.LEX_MACHINA_REPO || DEFAULT_REPO;
  const branch = env.LEX_MACHINA_BRANCH || DEFAULT_BRANCH;
  const url = `https://raw.githubusercontent.com/${repo}/${branch}/${relPath.replace(/^\/+/, "")}`;

  const cache = (caches as any).default;
  const cacheReq = new Request(url, { method: "GET" });
  let resp: Response | undefined = cache ? await cache.match(cacheReq) : undefined;

  if (!resp) {
    const upstream = await fetch(url, {
      headers: { "User-Agent": "lex-machina-edge-mcp/3.0" }
    });
    if (!upstream.ok) return null;
    resp = new Response(upstream.body, {
      status: 200,
      headers: {
        "Content-Type": "text/plain; charset=utf-8",
        "Cache-Control": "public, max-age=300"
      }
    });
    if (cache) await cache.put(cacheReq, resp.clone());
  }
  return await resp.text();
}

async function fetchCorpusJson(env: Env, relPath: string): Promise<any | null> {
  const txt = await fetchCorpusText(env, relPath);
  if (!txt) return null;
  try {
    return JSON.parse(txt);
  } catch {
    return null;
  }
}

async function fetchSovDashCaseLawFeed(): Promise<any[]> {
  const url = "https://raw.githubusercontent.com/a-vip/sovdash-caselaw-engine/main/dist/ai-cases.json";
  try {
    const cache = (caches as any).default;
    const cacheReq = new Request(url, { method: "GET" });
    let resp: Response | undefined = cache ? await cache.match(cacheReq) : undefined;
    if (!resp) {
      const upstream = await fetch(url, { headers: { "User-Agent": "lex-machina-edge-mcp/3.0" } });
      if (!upstream.ok) return [];
      resp = new Response(upstream.body, {
        status: 200,
        headers: { "Content-Type": "application/json", "Cache-Control": "public, max-age=600" }
      });
      if (cache) await cache.put(cacheReq, resp.clone());
    }
    const parsed: any = await resp.json();
    return Array.isArray(parsed?.cases) ? parsed.cases : [];
  } catch {
    return [];
  }
}

function normalizeProvision(prov: string): string {
  const p = prov.trim().replace(/^\/+|\/+$/g, "");
  if (p.endsWith(".md") && p.includes("/")) return p;
  const art = p.match(/^(?:article[-_\s]*)?(\d+)([a-z]?)$/i);
  if (art) return `articles/article-${art[1].padStart(3, "0")}${art[2].toLowerCase()}.md`;
  const rec = p.match(/^recital[-_\s]*(\d+)([a-z]?)(?:\.md)?$/i);
  if (rec) return `recitals/recital-${rec[1].padStart(3, "0")}${rec[2].toLowerCase()}.md`;
  const anx = p.match(/^annex[-_\s]*([ivxlc0-9a-z]+)(?:\.md)?$/i);
  if (anx) return `annexes/annex-${anx[1].toLowerCase()}.md`;
  return p.includes("/") ? (p.endsWith(".md") ? p : `${p}.md`) : `articles/${p}.md`;
}

function normalizeToken(tok: string): string {
  return tok
    .toLowerCase()
    .replace(/isation$/, "ization")
    .replace(/isations$/, "izations")
    .replace(/ised$/, "ized")
    .replace(/ising$/, "izing")
    .replace(/ise$/, "ize")
    .replace(/^defence$/, "defense")
    .replace(/^offence$/, "offense")
    .replace(/^behaviour$/, "behavior")
    .replace(/^labelling$/, "labeling");
}

function extractBodyLines(md: string): string[] {
  return md
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l && !l.startsWith("- **") && !l.startsWith("# "));
}

function tokenizeBlame(text: string): string[] {
  return text.match(/[A-Za-z0-9']+|[.,;:()\-]/g) || [];
}

/**
 * Sequential token-level institutional attribution matching Python `difflib.SequenceMatcher`
 * semantics via fast anchor-guided LCS alignment (zero dependencies, edge-CPU safe).
 */
function alignTokenOwners<T>(prevTokens: string[], prevOwners: T[], curTokens: string[], curOwner: T): T[] {
  const m = prevTokens.length;
  const n = curTokens.length;
  const newOwners: T[] = new Array(n).fill(curOwner);
  if (!m || !n) return newOwners;

  const pLow = prevTokens.map((t) => t.toLowerCase());
  const cLow = curTokens.map((t) => t.toLowerCase());

  // Exact flat-array LCS DP when matrix fits comfortably in Worker memory/CPU budget
  if (m * n <= 1600000) {
    const cols = n + 1;
    const dp = new Uint16Array((m + 1) * cols);
    for (let i = m - 1; i >= 0; i--) {
      const row = i * cols;
      const nextRow = (i + 1) * cols;
      const tokI = pLow[i];
      for (let j = n - 1; j >= 0; j--) {
        if (tokI === cLow[j]) {
          dp[row + j] = dp[nextRow + j + 1] + 1;
        } else {
          const a = dp[nextRow + j];
          const b = dp[row + j + 1];
          dp[row + j] = a >= b ? a : b;
        }
      }
    }
    let i = 0;
    let j = 0;
    while (i < m && j < n) {
      if (pLow[i] === cLow[j]) {
        newOwners[j] = prevOwners[i];
        i++;
        j++;
      } else if (dp[(i + 1) * cols + j] >= dp[i * cols + j + 1]) {
        i++;
      } else {
        j++;
      }
    }
    return newOwners;
  }

  // Fallback for extraordinarily long articles (>1,250 tokens): 4-gram shingle anchor matching
  const shingleMap = new Map<string, number[]>();
  for (let i = 0; i + 3 < m; i++) {
    const key = `${pLow[i]} ${pLow[i + 1]} ${pLow[i + 2]} ${pLow[i + 3]}`;
    const arr = shingleMap.get(key);
    if (arr) arr.push(i);
    else shingleMap.set(key, [i]);
  }
  let lastPrev = 0;
  for (let j = 0; j + 3 < n; j++) {
    const key = `${cLow[j]} ${cLow[j + 1]} ${cLow[j + 2]} ${cLow[j + 3]}`;
    const hits = shingleMap.get(key);
    if (!hits) continue;
    const matchIdx = hits.find((idx) => idx >= lastPrev) ?? hits[0];
    for (let k = 0; k < 4; k++) newOwners[j + k] = prevOwners[matchIdx + k];
    lastPrev = matchIdx;
  }
  return newOwners;
}

async function resolveConcordance(env: Env, instPath: string, normProv: string, targetStage: string): Promise<{ mapped: string; recitals: string[] }> {
  const conc = (await fetchCorpusJson(env, "concordance.json")) || { concordances: {} };
  const list = (conc.concordances || {})[instPath] || [];
  for (const entry of list) {
    const vals = Object.values(entry.stage_map || {});
    if (vals.includes(normProv) || entry.norm_id === normProv) {
      return {
        mapped: (entry.stage_map || {})[targetStage] || normProv,
        recitals: entry.recitals || []
      };
    }
  }
  return { mapped: normProv, recitals: [] };
}

async function fetchProvisionAtStage(env: Env, inst: any, ver: any, normProv: string): Promise<{ text: string | null; resolved: string; recitals: string[] }> {
  if (["overview", "summary", "full", "*", "instrument"].includes(normProv.toLowerCase().replace(/^articles\/|\.md$/g, ""))) {
    const instMd = (await fetchCorpusText(env, `${inst.path}/instrument.md`)) || (await fetchCorpusText(env, `${inst.path}/articles/article-001.md`));
    if (instMd) return { text: instMd.slice(0, 14000), resolved: "instrument.md", recitals: [] };
  }
  const { mapped, recitals } = await resolveConcordance(env, inst.path, normProv, ver.stage);
  const numMatch = normProv.match(/(\d{3}[a-z]?)\.md$/i);
  const altCands = numMatch
    ? [
        `sections/section-${numMatch[1]}.md`,
        `principles/principle-${numMatch[1]}.md`,
        `paragraphs/paragraph-${numMatch[1]}.md`
      ]
    : [];
  const allCands = Array.from(new Set([mapped, normProv, ...altCands]));
  for (const cand of allCands) {
    const t = await fetchCorpusText(env, `versions/${inst.path}/${ver.stage}/${cand}`);
    if (t) return { text: t, resolved: cand, recitals };
  }
  const latestNonPatch = resolveStage(inst, undefined);
  if (ver === latestNonPatch || ver === inst.versions[inst.versions.length - 1] || ver.source_type === "regulatory_supplement" || ver.patch_mode) {
    for (const cand of allCands) {
      const t = await fetchCorpusText(env, `${inst.path}/${cand}`);
      if (t) return { text: t, resolved: cand, recitals };
    }
  }
  return { text: null, resolved: mapped, recitals };
}

function resolveStage(inst: any, asOf?: string): any {
  const versions = inst.versions || [];
  if (!asOf || ["latest", "head", "current"].includes(asOf.trim().toLowerCase())) {
    const nonPatch = versions.filter((v: any) => !v.patch_mode);
    return nonPatch.length ? nonPatch[nonPatch.length - 1] : versions[versions.length - 1];
  }
  const q = asOf.trim().toLowerCase();
  const direct = versions.find(
    (v: any) =>
      v.stage.toLowerCase() === q ||
      v.stage.toLowerCase().includes(q) ||
      v.stage_label.toLowerCase().includes(q) ||
      (v.document_symbol || "").toLowerCase().includes(q) ||
      v.date === q
  );
  if (direct) return direct;
  const dated = versions.filter((v: any) => v.date <= q);
  return dated.length ? dated[dated.length - 1] : versions[versions.length - 1];
}

function simpleLineDiff(linesA: string[], linesB: string[]): { added: number; removed: number; unified: string } {
  const setA = new Set(linesA);
  const setB = new Set(linesB);
  const out: string[] = [];
  let added = 0;
  let removed = 0;
  for (const l of linesA) {
    if (!setB.has(l)) {
      out.push(`- ${l}`);
      removed++;
    }
  }
  for (const l of linesB) {
    if (!setA.has(l)) {
      out.push(`+ ${l}`);
      added++;
    } else {
      out.push(`  ${l}`);
    }
  }
  return { added, removed, unified: out.join("\n") };
}

async function checkApplicability(env: Env, args: Record<string, any>): Promise<any> {
  const app = (await fetchCorpusJson(env, "applicability.json")) || { rules: [] };
  const instPath = String(args.instrument_path || "").replace(/^\/+|\/+$/g, "").toLowerCase();
  const rawProv = String(args.provision || "*");
  const prov = ["*", "all", ""].includes(rawProv.trim()) ? "*" : normalizeProvision(rawProv);
  const asOf = args.as_of_date || new Date().toISOString().slice(0, 10);
  const placed = args.placed_on_market_date || null;

  const rule =
    (app.rules || []).find((r: any) => r.instrument_path.toLowerCase() === instPath && (r.provisions.includes(prov) || r.provisions.includes(rawProv.toLowerCase()))) ||
    (app.rules || []).find((r: any) => r.instrument_path.toLowerCase() === instPath && r.provisions.includes("*"));
  if (!rule) return { instrument_path: instPath, provision: prov, as_of_date: asOf, legal_status: "NO_BITEMPORAL_RULE_RECORDED" };

  let status = "ENFORCEABLE";
  if (rule.revoked_date && asOf >= rule.revoked_date) status = "REVOKED";
  else if (rule.status_override === "OPEN_FOR_SIGNATURE_PENDING_40_RATIFICATIONS") status = "NOT_YET_IN_FORCE_PENDING_RATIFICATIONS";
  else if (rule.status_override === "PENDING_LEGISLATION_NOT_YET_ENACTED") status = "PENDING_LEGISLATION_NOT_YET_ENACTED";
  else if (["VOLUNTARY_GOVERNANCE_FRAMEWORK", "VOLUNTARY_CERTIFIABLE_STANDARD"].includes(rule.status_override)) status = rule.status_override;
  else if (rule.entry_into_application && asOf < rule.entry_into_application) status = "IN_FORCE_NOT_YET_APPLICABLE";
  else if (placed && rule.legacy_cutoff_date && rule.legacy_transition_deadline && placed < rule.legacy_cutoff_date && asOf < rule.legacy_transition_deadline) {
    status = "LEGACY_TRANSITION_GRACE_PERIOD";
  }

  return {
    ...rule,
    provision: prov,
    as_of_date: asOf,
    placed_on_market_date: placed,
    effective_entry_into_application: rule.entry_into_application || null,
    legal_status: status
  };
}

async function executeTool(env: Env, name: string, args: Record<string, any>): Promise<any> {
  const catalog = (await fetchCorpusJson(env, "catalog.json")) || { instruments: [] };
  const findInst = (p: string) =>
    (catalog.instruments || []).find((i: any) => i.path.toLowerCase() === p.replace(/^\/+|\/+$/g, "").toLowerCase() || i.id.toLowerCase() === p.toLowerCase());

  if (name === "list_instruments") {
    let list = catalog.instruments || [];
    if (args.jurisdiction) {
      const jf = String(args.jurisdiction).toLowerCase();
      list = list.filter((i: any) => i.jurisdiction.toLowerCase() === jf || i.path.toLowerCase().startsWith(`${jf}/`));
    }
    if (args.domain) {
      const df = String(args.domain).toLowerCase();
      list = list.filter((i: any) => (i.domain || "").toLowerCase() === df);
    }
    if (args.country) {
      const cc = resolveCountryCode(String(args.country));
      list = list.filter((i: any) => {
        const codes: string[] = (i.country_codes || []).map((c: string) => c.toLowerCase());
        return codes.includes(cc) || i.path.toLowerCase().includes(`/${cc}/`) || i.title.toLowerCase().includes(String(args.country).toLowerCase());
      });
    }
    return { count: list.length, instruments: list };
  }

  if (name === "get_jurisdiction_brief") {
    const rawQ = String(args.country_or_slug || "").trim();
    const cc = resolveCountryCode(rawQ);
    const asOf = args.as_of_date || new Date().toISOString().slice(0, 10);
    const incMulti = args.include_multilateral !== false;
    const incCase = args.include_caselaw !== false;

    const allInsts: any[] = catalog.instruments || [];
    const directMatches = allInsts.filter((i: any) => {
      const codes: string[] = (i.country_codes || []).map((c: string) => c.toLowerCase());
      return codes.includes(cc) && !["global"].includes(cc);
    });
    const primaryStatutes = directMatches.filter((i: any) => i.jurisdiction !== "caselaw" && i.jurisdiction !== "ihl" && i.jurisdiction !== "un" && i.jurisdiction !== "coe" && i.jurisdiction !== "standards");
    const multilateral = incMulti
      ? allInsts.filter((i: any) => {
          const codes: string[] = (i.country_codes || []).map((c: string) => c.toLowerCase());
          const isTreatyBucket = ["un", "ihl", "coe", "standards"].includes(i.jurisdiction);
          return isTreatyBucket && (codes.includes(cc) || codes.includes("global") || cc === "un" || cc === "ihl");
        })
      : [];
    const caselaw = incCase
      ? allInsts.filter((i: any) => {
          const codes: string[] = (i.country_codes || []).map((c: string) => c.toLowerCase());
          return i.jurisdiction === "caselaw" && (codes.includes(cc) || codes.includes("global") || cc === "caselaw");
        })
      : [];

    const app = (await fetchCorpusJson(env, "applicability.json")) || { rules: [] };
    const enrich = (inst: any) => {
      const rule = (app.rules || []).find((r: any) => r.instrument_path.toLowerCase() === inst.path.toLowerCase());
      const latestVer = resolveStage(inst, undefined);
      return {
        path: inst.path,
        title: inst.title,
        short_title: inst.short_title,
        domain: inst.domain,
        status: inst.status,
        in_force_date: inst.in_force_date,
        latest_stage: latestVer?.stage,
        source_url: latestVer?.source_url || "",
        bitemporal_note: rule?.scope_note || inst.versions?.[inst.versions.length - 1]?.summary || "",
        penalty_ceiling: rule?.penalty_ceiling || null,
        effective_date: rule?.entry_into_application || inst.in_force_date || null
      };
    };

    // Fetch up to 6 live primary excerpts for direct statutes + key precedents
    const excerptTargets = [...primaryStatutes.slice(0, 4), ...caselaw.slice(0, 2), ...(primaryStatutes.length ? [] : multilateral.slice(0, 4))];
    const excerpts: any[] = [];
    for (const inst of excerptTargets) {
      const ver = resolveStage(inst, undefined);
      const res = await fetchProvisionAtStage(env, inst, ver, "articles/article-001.md");
      if (res.text) {
        excerpts.push({
          instrument_path: inst.path,
          short_title: inst.short_title,
          provision: res.resolved,
          stage: ver.stage,
          excerpt: extractBodyLines(res.text).join(" ").slice(0, 900)
        });
      }
    }

    const ptReg = (await fetchCorpusJson(env, "policy-tracker-registry.json")) || { regulations: [] };
    const ptMatches = (ptReg.regulations || []).filter((r: any) =>
      String(r.country_code || "").toLowerCase() === cc || String(r.country || "").toLowerCase() === rawQ.toLowerCase()
    );
    const ptByStatus: Record<string, number> = {};
    for (const r of ptMatches) ptByStatus[r.status] = (ptByStatus[r.status] || 0) + 1;
    const ptSorted = [...ptMatches].sort((a: any, b: any) => (b.authority_score || 0) - (a.authority_score || 0) || String(b.date || "").localeCompare(String(a.date || "")));

    return {
      query: rawQ,
      resolved_country_code: cc,
      as_of_date: asOf,
      primary_statutes_count: primaryStatutes.length,
      multilateral_treaties_count: multilateral.length,
      caselaw_count: caselaw.length,
      primary_statutes: primaryStatutes.map(enrich),
      caselaw: caselaw.map(enrich),
      multilateral_and_ihl: multilateral.map(enrich),
      primary_excerpts: excerpts,
      policy_tracker_summary: {
        total: ptMatches.length,
        by_status: ptByStatus,
        top_entries: ptSorted.slice(0, 8).map((r: any) => ({
          id: r.id,
          title: r.title,
          status: r.status,
          legal_force: r.legal_force,
          sub_jurisdiction: r.sub_jurisdiction,
          date: r.date,
          authority_score: r.authority_score,
          bitemporal_audit_note: r.bitemporal_audit_note || null,
          source_url: r.source_url
        }))
      }
    };
  }

  if (name === "get_provision") {
    const inst = findInst(String(args.instrument_path || ""));
    if (!inst) return { error: `Unknown instrument_path: ${args.instrument_path}` };
    const ver = resolveStage(inst, args.as_of);
    const normProv = normalizeProvision(String(args.provision || ""));
    const { text, resolved, recitals } = await fetchProvisionAtStage(env, inst, ver, normProv);
    if (!text) return { error: `PROVISION NOT IN CORPUS: ${inst.path}/${normProv}@${ver.stage}` };
    const provManifest = await fetchCorpusJson(env, "provenance.json");
    const pStage = (provManifest?.stages || []).find((s: any) => s.instrument_path === inst.path && s.stage === ver.stage);
    return {
      instrument_path: inst.path,
      title: inst.title,
      requested_provision: normProv,
      resolved_provision: resolved,
      renumbered_via_concordance: resolved !== normProv,
      linked_recitals: recitals,
      stage: ver.stage,
      stage_label: ver.stage_label,
      date: ver.date,
      institutional_author: `${ver.author_name} <${ver.author_email}>`,
      sha256: pStage?.sha256_raw || null,
      provenance_mode: pStage?.provenance_mode || "unknown",
      source_url: pStage?.final_url || ver.source_url || null,
      markdown: text
    };
  }

  if (name === "diff_provisions") {
    const inst = findInst(String(args.instrument_path || ""));
    if (!inst) return { error: `Unknown instrument_path: ${args.instrument_path}` };
    const verA = resolveStage(inst, args.stage_a);
    let verB = resolveStage(inst, args.stage_b);
    const normProv = normalizeProvision(String(args.provision || ""));
    const resA = await fetchProvisionAtStage(env, inst, verA, normProv);
    let resB = await fetchProvisionAtStage(env, inst, verB, normProv);
    let stageBNote: string | null = null;
    if (verB?.patch_mode && (!resB.text || resB.text === resA.text)) {
      const nonPatch = resolveStage(inst, undefined);
      if (nonPatch && nonPatch.stage !== verA.stage) {
        const altB = await fetchProvisionAtStage(env, inst, nonPatch, normProv);
        if (altB.text) {
          verB = nonPatch;
          resB = altB;
          stageBNote = `Resolved patch_mode stage '${args.stage_b}' to latest substantive stage '${nonPatch.stage}'.`;
        }
      }
    }
    const diff = simpleLineDiff(extractBodyLines(resA.text || ""), extractBodyLines(resB.text || ""));
    return {
      instrument_path: inst.path,
      requested_provision: normProv,
      concordance_resolved: { stage_a_provision: resA.resolved, stage_b_provision: resB.resolved },
      stage_a: { stage: verA.stage, date: verA.date, author: `${verA.author_name} <${verA.author_email}>` },
      stage_b: { stage: verB.stage, date: verB.date, author: `${verB.author_name} <${verB.author_email}>` },
      note: stageBNote,
      stats: { lines_added: diff.added, lines_removed: diff.removed },
      unified_diff: diff.unified
    };
  }

  if (name === "blame_provision") {
    const inst = findInst(String(args.instrument_path || ""));
    if (!inst) return { error: `Unknown instrument_path: ${args.instrument_path}` };
    const normProv = normalizeProvision(String(args.provision || ""));
    const snapshots: Array<{ ver: any; lines: string[]; resolved: string }> = [];

    for (const ver of inst.versions || []) {
      if (ver.source_type === "regulatory_supplement" || ver.patch_mode) continue;
      const res = await fetchProvisionAtStage(env, inst, ver, normProv);
      if (!res.text) continue;
      const lines = extractBodyLines(res.text);
      if (lines.length) snapshots.push({ ver, lines, resolved: res.resolved });
    }

    if (!snapshots.length) return { error: `Provision '${normProv}' not found across stages of '${inst.path}'.` };

    const metaOf = (ver: any) => ({
      stage: ver.stage,
      stage_label: ver.stage_label,
      date: ver.date,
      document_symbol: ver.document_symbol,
      author: `${ver.author_name} <${ver.author_email}>`
    });

    let prevTokens = tokenizeBlame(snapshots[0].lines.join(" "));
    let prevOwners = new Array(prevTokens.length).fill(metaOf(snapshots[0].ver));

    for (let s = 1; s < snapshots.length; s++) {
      const curTokens = tokenizeBlame(snapshots[s].lines.join(" "));
      const curMeta = metaOf(snapshots[s].ver);
      prevOwners = alignTokenOwners(prevTokens, prevOwners, curTokens, curMeta);
      prevTokens = curTokens;
    }

    const latest = snapshots[snapshots.length - 1];
    const latestClauses = latest.lines.flatMap((l) => l.split(/(?<=[.;:])\s+/).filter(Boolean));
    let cursor = 0;
    const blame = latestClauses.map((clause, idx) => {
      const cToks = tokenizeBlame(clause);
      const slice = prevOwners.slice(cursor, cursor + cToks.length);
      cursor += cToks.length;
      const owners = slice.length ? slice : [metaOf(latest.ver)];

      const counts = new Map<string, { meta: any; count: number }>();
      for (const o of owners) {
        const k = `${o.author} [${o.stage}@${o.date}]`;
        const prev = counts.get(k);
        if (prev) prev.count++;
        else counts.set(k, { meta: o, count: 1 });
      }
      const sorted = Array.from(counts.values()).sort((a, b) => b.count - a.count);
      const dom = sorted[0].meta;
      const total = Math.max(1, owners.length);

      return {
        clause_number: idx + 1,
        primary_institutional_author: dom.author,
        introduced_in_stage: dom.stage,
        introduced_on_date: dom.date,
        document_symbol: dom.document_symbol,
        contributors: sorted.map((s) => ({
          institutional_author: s.meta.author,
          stage: s.meta.stage,
          date: s.meta.date,
          token_share_pct: Number(((100 * s.count) / total).toFixed(1))
        })),
        text: clause
      };
    });

    return {
      instrument_path: inst.path,
      provision: normProv,
      attribution_algorithm: "sequential_token_lcs_concordance_v3",
      latest_stage: latest.ver.stage,
      latest_date: latest.ver.date,
      stages_analyzed: snapshots.map((s) => ({
        stage: s.ver.stage,
        date: s.ver.date,
        provision: s.resolved,
        author: `${s.ver.author_name} <${s.ver.author_email}>`
      })),
      blame
    };
  }

  if (name === "check_applicability") {
    return await checkApplicability(env, args);
  }

  if (name === "verify_citations") {
    const draft = String(args.draft_text || "");
    const asOf = args.as_of_date || new Date().toISOString().slice(0, 10);
    const detectors: Array<[RegExp, string]> = [
      [/EU\s+AI\s+Act|Regulation\s*\(EU\)\s*2024\/1689/gi, "eu/ai-act"],
      [/\bGDPR\b|Regulation\s*\(EU\)\s*2016\/679/gi, "eu/gdpr"],
      [/Digital\s+Services\s+Act|\bDSA\b|Regulation\s*\(EU\)\s*2022\/2065/gi, "eu/dsa"],
      [/Digital\s+Markets\s+Act|\bDMA\b|Regulation\s*\(EU\)\s*2022\/1925/gi, "eu/dma"],
      [/Data\s+Governance\s+Act|\bDGA\b|Regulation\s*\(EU\)\s*2022\/868/gi, "eu/dga"],
      [/Energy\s+Efficiency\s+Directive|\bEED\b|Directive\s*\(EU\)\s*2023\/1791/gi, "eu/datacenter/eed-2023"],
      [/Critical\s+Entities\s+Resilience|\bCER\b|Directive\s*\(EU\)\s*2022\/2557/gi, "eu/cyber/cer"],
      [/EU\s+Data\s+Act|Regulation\s*\(EU\)\s*2023\/2854/gi, "eu/data-act"],
      [/Product\s+Liability\s+Directive|Directive\s*\(EU\)\s*2024\/2853/gi, "eu/product-liability"],
      [/Cyber\s+Resilience\s+Act|\bCRA\b|Regulation\s*\(EU\)\s*2024\/2847/gi, "eu/cyber/cra"],
      [/NIS\s*2|Directive\s*\(EU\)\s*2022\/2555/gi, "eu/cyber/nis2"],
      [/\bDORA\b|Regulation\s*\(EU\)\s*2022\/2554/gi, "eu/cyber/dora"],
      [/CETS\s*(?:No\.?\s*)?225|CoE\s+AI\s+Convention/gi, "coe/ai-convention"],
      [/Additional\s+Protocol\s+II|\bAP\s*II\b/gi, "ihl/additional-protocol-ii"],
      [/Additional\s+Protocol\s+I\b|\bAP\s*I\b|Geneva\s+Conventions?/gi, "ihl/geneva-conventions"],
      [/\bTPNW\b|Treaty\s+on\s+the\s+Prohibition\s+of\s+Nuclear\s+Weapons/gi, "ihl/tpnw"],
      [/Rome\s+Statute/gi, "ihl/rome-statute"],
      [/\bICCPR\b|International\s+Covenant\s+on\s+Civil\s+and\s+Political\s+Rights/gi, "un/iccpr-and-ungps"],
      [/UN\s+Cybercrime\s+Convention|Hanoi\s+Convention|A\/RES\/79\/243/gi, "un/cybercrime-convention"],
      [/Budapest\s+Convention|ETS\s*(?:No\.?\s*)?185/gi, "coe/budapest-convention"]
    ];

    const checks: any[] = [];
    const seen = new Set<string>();
    const warnings: string[] = [];
    const fetchedForQuotes: Array<{ label: string; text: string }> = [];

    for (const sent of draft.split(/(?<=[.!?\n])\s+/)) {
      const anchors: Array<{ idx: number; path: string; label: string }> = [];
      for (const [rx, path] of detectors) {
        for (const m of sent.matchAll(rx)) {
          anchors.push({ idx: m.index ?? 0, path, label: m[0] });
        }
      }
      if (!anchors.length) continue;
      anchors.sort((a, b) => a.idx - b.idx);

      for (const am of sent.matchAll(/\bArticles?\s+(\d+[a-z]?)\b/gi)) {
        const pos = am.index ?? 0;
        const preceding = anchors.filter((a) => a.idx <= pos);
        const anc = preceding.length ? preceding[preceding.length - 1] : anchors[0];
        const normProv = normalizeProvision(am[1]);
        const key = `${anc.path}::${normProv}`;
        if (seen.has(key)) continue;
        seen.add(key);

        const inst = findInst(anc.path);
        let text: string | null = null;
        if (inst) {
          const latest = resolveStage(inst, undefined);
          text = (await fetchProvisionAtStage(env, inst, latest, normProv)).text;
          if (!text && anc.path === "eu/ai-act") {
            text = (await fetchProvisionAtStage(env, inst, resolveStage(inst, "official_journal_final"), normProv)).text;
          }
        }
        const bitemp = await checkApplicability(env, { instrument_path: anc.path, provision: normProv, as_of_date: asOf });
        const verdict = !text ? "NOT_IN_CORPUS_OR_NONEXISTENT" : bitemp.legal_status === "REVOKED" ? "REVOKED" : "VERIFIED";
        if (text) fetchedForQuotes.push({ label: `${anc.path}/${normProv}`, text });
        checks.push({ citation_match: `${anc.label} ${am[0]}`, instrument_path: anc.path, provision: normProv, verdict, bitemporal_status: bitemp.legal_status });
      }
    }

    if (/Executive\s+Order\s+14110|\bEO\s*14110\b/i.test(draft) && !/revok|rescind|repeal/i.test(draft)) {
      warnings.push("CRITICAL BITEMPORAL WARNING: Draft cites US Executive Order 14110 without noting its formal revocation on 2025-01-20.");
      checks.push({ citation_match: "Executive Order 14110", instrument_path: "national/us/nist-ai-rmf", provision: "eo-14110", verdict: "REVOKED_STATUTE_CITED_AS_ACTIVE", bitemporal_status: "REVOKED" });
    }

    if (/PL\s*2338(?:\/2023)?/i.test(draft) && /\b(?:enacted|in\s+force|currently\s+enforceable)\b/i.test(draft) && !/pending|bill|not\s+yet\s+enacted|chamber\s+of\s+deputies|review/i.test(draft)) {
      warnings.push("BITEMPORAL STATUS WARNING: Brazil PL 2338/2023 remains pending in the Chamber of Deputies Special Committee — it is NOT YET ENACTED.");
    }

    if (/\b(?:Bill\s+C-27|\bAIDA\b)\b/i.test(draft) && /\b(?:enacted|in\s+force|passed|binding\s+canadian)\b/i.test(draft) && !/died|prorog|not\s+enacted|lapsed|terminated/i.test(draft)) {
      warnings.push("BITEMPORAL STATUS WARNING: Canada Bill C-27 (AIDA/CPPA) died on parliamentary prorogation on 2025-01-06 — it is NOT enacted Canadian law (cite PIPEDA and Quebec Law 25 instead).");
    }

    if (/Mobilguru|C-829\/26|C-245\/25|C-159\/25/i.test(draft) && /\b(?:ruled|held|final\s+judgment|decided)\b/i.test(draft) && !/pending|preliminary\s+reference|request\s+for/i.test(draft)) {
      warnings.push("JUDICIAL STATUS WARNING: CJEU EU AI Act cases C-829/26 (Mobilguru), C-245/25 (DZI), and C-159/25 (Rowicz) are PENDING preliminary references, not yet final judgments.");
    }

    // 2025-2026 Case-Law Traps (v8.0 parity)
    if (/Thomson\s+Reuters\s+v\.?\s+Ross|Ross\s+Intelligence/i.test(draft) && /\b(?:fair\s+use\s+(?:was\s+)?(?:upheld|granted|won|protected|established)|won\s+on\s+fair\s+use)\b/i.test(draft) && !/reject|denied|no\s+fair\s+use|against\s+ross|non-?transformative|affirmed|not\s+fair\s+use/i.test(draft)) {
      warnings.push("CASE-LAW STATUS WARNING: In Thomson Reuters v. Ross Intelligence (3d Cir. Sept 2026), the Third Circuit REJECTED fair use for copying Westlaw headnotes — do not cite it as upholding fair use.");
    }
    if (/Bartz\s+v\.?\s+Anthropic/i.test(draft) && /\b(?:blanket\s+fair\s+use|all\s+training\s+data|pirated\s+(?:books|libraries)\s+(?:were\s+)?(?:held|deemed)\s+fair\s+use)\b/i.test(draft) && !/shadow\s+librar|1\.5\s*billion|settlement|not\s+fair\s+use|distinguish|non-?fair/i.test(draft)) {
      warnings.push("CASE-LAW STATUS WARNING: Bartz v. Anthropic did NOT grant blanket fair use for pirated shadow libraries — Anthropic agreed to a ~$1.5B settlement over pirated books.");
    }
    if (/Raw\s+Story(?:\s+v\.?\s+OpenAI)?/i.test(draft) && /\b(?:permanently\s+dismissed|killed\s+dmca|ended\s+dmca|barred\s+dmca)\b/i.test(draft) && !/vacat|remand|reinstat|reviv/i.test(draft)) {
      warnings.push("CASE-LAW STATUS WARNING: Raw Story v. OpenAI did NOT permanently kill DMCA § 1202 claims — the Second Circuit vacated and remanded the district dismissal in 2026.");
    }

    // Judicial precedent audit: match catalog caselaw + verified SovDash Case Law Engine rulings
    const draftLow = draft.toLowerCase();
    const draftNorm = draftLow.replace(/[^a-z0-9]+/g, " ");
    const seenCases = new Set<string>();
    const sovCases = await fetchSovDashCaseLawFeed();

    for (const c of sovCases) {
      const id = String(c.id || "");
      if (!id || seenCases.has(id)) continue;
      const citation = String(c.citation || "");
      const citCore = citation.replace(/\(.*?\)/g, "").trim();
      const caseTitle = String(c.caseName || "");
      const baseTitle = caseTitle.replace(/\(.*?\)/g, "").trim();
      const partyTokens = baseTitle.split(/\s+(?:v\.|vs\.?|con|against)\s+/i).map((t: string) => t.trim().toLowerCase()).filter((t: string) => t.length >= 5);

      const matchedCit = citCore.length >= 6 && draftLow.includes(citCore.toLowerCase());
      const matchedTitle = baseTitle.length >= 8 && draftNorm.includes(baseTitle.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim());
      const matchedParties = partyTokens.length >= 2 && partyTokens.every((pt: string) => draftLow.includes(pt.split(/\s+/)[0]));

      if (matchedCit || matchedTitle || matchedParties) {
        seenCases.add(id);
        checks.push({
          citation_match: `${baseTitle}${citCore ? ` (${citCore})` : ""}`,
          instrument_path: `caselaw/${id}`,
          provision: citCore || "judgment_final",
          verdict: "VERIFIED_CASE_LAW",
          bitemporal_status: String(c.status || "BINDING_PRECEDENT").toUpperCase().replace(/\s+/g, "_"),
          court: c.court || "",
          court_tier: c.courtTier || "",
          authority_score: Number(c.authorityScore || 90),
          source_url: c.sourceUrl || c.url || ""
        });
      }
    }

    for (const inst of (catalog.instruments || []).filter((i: any) => i.jurisdiction === "caselaw")) {
      const slugKey = String(inst.id || "").replace(/^caselaw-/, "");
      if (seenCases.has(slugKey) || seenCases.has(inst.id)) continue;
      const shortT = String(inst.short_title || "").trim();
      const citSym = String(inst.citation || inst.versions?.[0]?.document_symbol || "").trim();
      if ((citSym.length >= 6 && draftLow.includes(citSym.toLowerCase())) || (shortT.length >= 8 && draftLow.includes(shortT.toLowerCase()))) {
        seenCases.add(inst.id);
        checks.push({
          citation_match: shortT || inst.title,
          instrument_path: inst.path,
          provision: citSym || "judgment_final",
          verdict: "VERIFIED_CASE_LAW",
          bitemporal_status: String(inst.status || "BINDING_PRECEDENT").toUpperCase(),
          authority_score: Number(inst.authority_score || 92),
          source_url: inst.versions?.[0]?.source_url || ""
        });
      }
    }

    const quoteChecks: any[] = [];
    for (const qm of draft.matchAll(/"([^"]{30,400})"/g)) {
      const q = qm[1].replace(/\s+/g, " ").trim();
      const qLow = q.toLowerCase();
      let matched: string | null = null;
      for (const src of fetchedForQuotes) {
        if (src.text.replace(/\s+/g, " ").toLowerCase().includes(qLow)) {
          matched = src.label;
          break;
        }
      }
      quoteChecks.push({
        quote_excerpt: q.length > 120 ? q.slice(0, 120) + "..." : q,
        verdict: matched ? "EXACT_MATCH" : (fetchedForQuotes.length ? "UNVERIFIED_OR_PARAPHRASED" : "NO_CITED_PROVISION_TO_CHECK"),
        matched_source: matched
      });
    }

    const failed = checks.filter((c) => ["NOT_IN_CORPUS_OR_NONEXISTENT", "REVOKED_STATUTE_CITED_AS_ACTIVE"].includes(c.verdict));

    // Atomic Claim-Level Audit (sentence-by-sentence breakdown + selective abstention)
    const rawSents = draft.split(/(?<=[.!?\n])\s+/).map((s) => s.trim()).filter((s) => s.length >= 12).slice(0, 25);
    const warnTriggers: Array<[RegExp, string]> = [
      [/Executive\s+Order\s+14110|\bEO\s*14110\b/i, "EO 14110 warning"],
      [/PL\s*2338(?:\/2023)?/i, "Brazil PL 2338 warning"],
      [/\b(?:Bill\s+C-27|AIDA)\b/i, "Canada Bill C-27 warning"],
      [/Thomson\s+Reuters\s+v\.?\s+Ross|Ross\s+Intelligence/i, "Ross 3d Cir. warning"],
      [/Bartz\s+v\.?\s+Anthropic/i, "Bartz settlement warning"],
      [/Raw\s+Story/i, "Raw Story 2d Cir. warning"]
    ];
    const claimLevelAudit = rawSents.map((sent, idx) => {
      const sLow = sent.toLowerCase();
      const artMatch = (p: string) => {
        const m = String(p || "").match(/article-(\d+)/);
        return m ? `article ${Number(m[1])}` : "";
      };
      const fRefs = failed
        .filter((c) => sLow.includes(String(c.citation_match || "").toLowerCase()) || (artMatch(c.provision) && sLow.includes(artMatch(c.provision))))
        .map((c) => c.citation_match);
      const wRefs = warnTriggers
        .filter(([rx, lbl]) => rx.test(sent) && warnings.some((w) => w.toLowerCase().includes(lbl.split(" ")[0].toLowerCase())))
        .map(([, lbl]) => lbl);
      const vRefs = checks
        .filter((c) => ["VERIFIED", "VERIFIED_CASE_LAW", "VERIFIED_TEXT_NOT_YET_APPLICABLE"].includes(c.verdict))
        .filter((c) => sLow.includes(String(c.citation_match || "").toLowerCase()) || (artMatch(c.provision) && sLow.includes(artMatch(c.provision))))
        .map((c) => c.citation_match);
      if (fRefs.length || wRefs.length) {
        return { sentence_index: idx + 1, claim_text: sent.slice(0, 220), status: "CONTRADICTED_OR_STALE", confidence: "HIGH_ERROR_DETECTED", evidence_refs: [...fRefs, ...wRefs].slice(0, 6) };
      }
      if (vRefs.length) {
        return { sentence_index: idx + 1, claim_text: sent.slice(0, 220), status: "SUPPORTED_BY_PRIMARY", confidence: "HIGH_PRIMARY_VERIFIED", evidence_refs: vRefs.slice(0, 6) };
      }
      return { sentence_index: idx + 1, claim_text: sent.slice(0, 220), status: "UNVERIFIED_ABSTAIN", confidence: "LOW_ABSTAIN_VERIFY_PRIMARY", evidence_refs: [] };
    });

    const abstainRec = failed.length > 0 || warnings.length > 0 || checks.length === 0;
    const calTier = abstainRec ? "LOW_ABSTAIN_VERIFY_PRIMARY" : "HIGH_PRIMARY_VERIFIED";
    const calScore = !abstainRec ? 92.0 : (failed.length ? 15.0 : (warnings.length ? 35.0 : 20.0));
    const plainSummary = `Checked ${checks.length} citation(s) across ${claimLevelAudit.length} sentence(s): ${checks.length - failed.length} verified, ${failed.length} failed, ${warnings.length} warning(s). ${!abstainRec ? "All detected citations grounded in primary corpus." : "Attorney verification / abstention recommended before relying on this text."}`;

    return {
      aba_formal_opinion_512_audit: !failed.length && !warnings.length ? "PASS" : "REQUIRES_ATTORNEY_CORRECTION",
      as_of_date: asOf,
      citations_checked: checks.length,
      citations_failed: failed.length,
      warnings,
      citation_checks: checks,
      quote_checks: quoteChecks,
      claim_level_audit: claimLevelAudit,
      plain_english_summary: plainSummary,
      confidence_calibration: {
        score_0_100: calScore,
        tier: calTier,
        abstention_recommended: abstainRec,
        human_advisory: plainSummary
      }
    };
  }

  if (name === "search_corpus") {
    const bm25 = await fetchCorpusJson(env, "bm25-index.json");
    if (!bm25) return { error: "bm25-index.json unavailable" };
    const qRaw = String(args.query || "");
    const qLow = qRaw.toLowerCase();
    const raw = (qLow.match(/[a-z0-9]{2,}/g) || []).map(normalizeToken);
    const expandTokens = (toks: string[]) => {
      const out: string[] = [];
      for (const t of toks) {
        out.push(t);
        if (LEGAL_SYNONYMS[t]) out.push(...LEGAL_SYNONYMS[t]);
      }
      return Array.from(new Set(out));
    };
    const terms = expandTokens(raw);
    const subParts = qRaw.split(/\s+(?:and|vs\.?|versus)\s+|;\s*|\?\s+/i).map((s) => s.trim()).filter(Boolean);
    const validSubs = subParts.filter((s) => ((s.toLowerCase().match(/[a-z0-9]{2,}/g) || []).length >= 2));
    const subQueries = validSubs.length >= 2 ? validSubs.slice(0, 3) : [];

    const jf = args.jurisdiction ? String(args.jurisdiction).toLowerCase() : null;
    const cf = args.country ? resolveCountryCode(String(args.country)) : null;
    const df = args.domain ? String(args.domain).toLowerCase() : null;
    const limit = Math.min(40, Math.max(1, Number(args.limit) || 20));
    const instByPath = new Map<string, any>((catalog.instruments || []).map((i: any) => [i.path.toLowerCase(), i]));
    const mentionsRevoked = /revok|14110|c-27|c27|lapsed|prorog/i.test(qLow);
    const primaryModes = new Set(["full_primary_xhtml_akn", "full_primary_pdf", "full_primary_html"]);

    const avgdl = bm25.avgdl || 100;
    const scoreTerms = (tList: string[]): Record<number, number> => {
      const scMap: Record<number, number> = {};
      for (const t of tList) {
        const plist = bm25.postings[t];
        if (!plist) continue;
        const idf = bm25.idf[t] || 1.0;
        for (const [docId, tf] of plist) {
          const doc = bm25.docs[docId];
          const inst = instByPath.get(String(doc.instrument_path || "").toLowerCase());
          if (jf && doc.jurisdiction.toLowerCase() !== jf) continue;
          if (df && String(doc.domain || inst?.domain || "").toLowerCase() !== df) continue;
          if (cf) {
            const codes: string[] = (inst?.country_codes || []).map((c: string) => c.toLowerCase());
            if (!codes.includes(cf) && doc.jurisdiction.toLowerCase() !== cf) continue;
          }
          const dl = doc.dl || 100;
          scMap[docId] = (scMap[docId] || 0) + idf * ((tf * 2.5) / (tf + 1.5 * (0.25 + 0.75 * (dl / avgdl))));
        }
      }
      return scMap;
    };

    const scores = scoreTerms(terms);
    const poolSet = new Set<number>(
      Object.entries(scores).sort((a, b) => b[1] - a[1]).slice(0, 60).map(([id]) => Number(id))
    );
    const subRankedLists: number[][] = [];
    const subHitCounts: Record<number, number> = {};
    for (const sq of subQueries) {
      const sqToks = expandTokens((sq.toLowerCase().match(/[a-z0-9]{2,}/g) || []).map(normalizeToken));
      const sqScores = scoreTerms(sqToks);
      const sqTop = Object.entries(sqScores).sort((a, b) => b[1] - a[1]).slice(0, 40).map(([id]) => Number(id));
      subRankedLists.push(sqTop);
      for (const did of sqTop) {
        subHitCounts[did] = (subHitCounts[did] || 0) + 1;
        poolSet.add(did);
      }
    }

    const pool = Array.from(poolSet).sort((a, b) => (scores[b] || 0) - (scores[a] || 0)).slice(0, 60);

    const phraseScore = (docId: number) => {
      const d = bm25.docs[docId];
      const hayT = `${d.instrument_title || ""} ${d.heading || ""}`.toLowerCase();
      const hayS = `${hayT} ${d.snippet || ""}`.toLowerCase();
      let sc = 0;
      for (const tok of raw) {
        if (hayT.includes(tok)) sc += 2.5;
        if (hayS.includes(tok)) sc += 0.8;
      }
      if (qLow.length >= 6 && hayS.includes(qLow)) sc += 6.0;
      return sc;
    };
    const phraseRanked = [...pool].sort((a, b) => phraseScore(b) - phraseScore(a) || (scores[b] || 0) - (scores[a] || 0));
    const authRanked = [...pool].sort((a, b) => {
      const da = bm25.docs[a];
      const db = bm25.docs[b];
      const wa = Number(da.authority_weight || 1.0) * (da.treatment_status === "revoked_or_lapsed" && !mentionsRevoked ? 0.65 : 1.0);
      const wb = Number(db.authority_weight || 1.0) * (db.treatment_status === "revoked_or_lapsed" && !mentionsRevoked ? 0.65 : 1.0);
      return (scores[b] || 0) * wb - (scores[a] || 0) * wa;
    });

    const bmRankMap = new Map<number, number>(pool.map((d, i) => [d, i + 1]));
    const phRankMap = new Map<number, number>(phraseRanked.map((d, i) => [d, i + 1]));
    const auRankMap = new Map<number, number>(authRanked.map((d, i) => [d, i + 1]));

    const rrf: Record<number, number> = {};
    for (const lst of [pool, phraseRanked, authRanked, ...subRankedLists]) {
      lst.forEach((docId, i) => {
        rrf[docId] = (rrf[docId] || 0) + 1.0 / (60.0 + i + 1);
      });
    }

    const top = Object.entries(rrf)
      .sort((a, b) => b[1] - a[1] || (scores[Number(b[0])] || 0) - (scores[Number(a[0])] || 0))
      .slice(0, limit)
      .map(([id, rrfSc]) => {
        const docId = Number(id);
        const doc = bm25.docs[docId];
        const inst = instByPath.get(String(doc.instrument_path || "").toLowerCase());
        const provMode = doc.provenance_mode || "unknown";
        const provTier = primaryModes.has(provMode) ? "PRIMARY_VERBATIM" : "STRUCTURED_BRIEF";
        const aWeight = Number(doc.authority_weight || 1.0);
        const tStatus = doc.treatment_status || "in_force";
        return {
          rrf_score: Number(rrfSc.toFixed(5)),
          bm25_score: Number((scores[docId] || 0).toFixed(3)),
          authority_weight: aWeight,
          treatment_status: tStatus,
          ...doc,
          domain: doc.domain || inst?.domain || null,
          country_codes: inst?.country_codes || [],
          corpus_url: `https://github.com/a-vip/lex-machina/blob/corpus/${doc.instrument_path}/${doc.provision}`,
          ranking_explanation: {
            bm25f_rank: bmRankMap.get(docId) ?? null,
            phrase_rank: phRankMap.get(docId) ?? null,
            authority_rank: auRankMap.get(docId) ?? null,
            authority_weight: aWeight,
            treatment_status: tStatus,
            provenance_tier: provTier,
            sub_query_hits: subHitCounts[docId] || 0
          }
        };
      });

    const topBm25 = top[0]?.bm25_score || 0;
    const topTier = top[0]?.ranking_explanation?.provenance_tier || "NONE";
    const topStatus = top[0]?.treatment_status || "none";
    const topDocId = top[0]?.id ?? -1;
    const uniqueRaw = Array.from(new Set(raw));
    const termCoverage = (toks: string[], docId: number) => {
      const uniq = Array.from(new Set(toks));
      if (!uniq.length || docId < 0) return 0;
      const hits = uniq.filter((t) => (bm25.postings[t] || []).some(([d]: [number, number]) => d === docId)).length;
      return hits / uniq.length;
    };
    let topCov = termCoverage(uniqueRaw, topDocId);
    for (const sq of subQueries) {
      const sqToks = (sq.toLowerCase().match(/[a-z0-9]{2,}/g) || []).map(normalizeToken);
      topCov = Math.max(topCov, termCoverage(sqToks, topDocId));
    }
    const lowCoverageAbstain = uniqueRaw.length >= 3 && topCov < 0.45;

    let calTier = "MODERATE_STRUCTURED_BRIEF";
    let calAbstain = false;
    let calScore = Math.min(79, 45 + Math.min(32, topBm25 * 2));
    let calAdv = "Grounded in structured corpus brief or moderate BM25F score. Cross-check primary official URL before formal legal reliance.";
    if (!top.length || topBm25 < 2.5 || lowCoverageAbstain) {
      calTier = "LOW_ABSTAIN_VERIFY_PRIMARY";
      calAbstain = true;
      calScore = Math.min(35, lowCoverageAbstain ? topCov * 50 : topBm25 * 10);
      calAdv = lowCoverageAbstain && top.length
        ? `Low query-term coverage (${Math.round(topCov * 100)}% of query terms matched top hit). Abstain from citing unverified provisions and verify directly against official gazettes.`
        : "Weak or zero lexical/structural match in corpus. Abstain from citing unverified provisions and verify directly against official gazettes.";
    } else if (topTier === "PRIMARY_VERBATIM" && topBm25 >= 6.0) {
      calTier = "HIGH_PRIMARY_VERIFIED";
      calScore = Math.min(98, 68 + Math.min(30, topBm25 * 1.4));
      calAdv = topStatus !== "revoked_or_lapsed"
        ? "Top hit is verbatim primary text. Still verify bitemporal status via check_applicability."
        : "Caution: Top hit carries revoked_or_lapsed treatment status — do not cite as active law.";
    }

    return {
      query: args.query,
      decomposed_sub_queries: subQueries,
      engine: "Hybrid-BM25F+Decomp+GraphRRF-v8",
      match_count: Object.keys(scores).length,
      confidence_calibration: {
        score_0_100: Number(calScore.toFixed(1)),
        tier: calTier,
        abstention_recommended: calAbstain,
        top_term_coverage: Number(topCov.toFixed(3)),
        top_provenance_tier: topTier,
        human_advisory: calAdv
      },
      results: top
    };
  }

  if (name === "fact_check_legal_claim") {
    const claim = String(args.claim || "").trim();
    const asOf = args.as_of_date || new Date().toISOString().slice(0, 10);
    const citationAudit = await executeTool(env, "verify_citations", { draft_text: claim, as_of_date: asOf });
    const fcJson = (await fetchCorpusJson(env, "fact-checks.json")) || { fact_checks: [] };
    const claimLow = claim.toLowerCase();
    const rawToks = (claimLow.match(/[a-z0-9]{2,}/g) || []).map(normalizeToken);
    const expanded = new Set<string>(rawToks);
    for (const t of rawToks) {
      if (LEGAL_SYNONYMS[t]) for (const s of LEGAL_SYNONYMS[t]) expanded.add(s);
    }

    const scored: Array<{ score: number; entry: any }> = [];
    for (const entry of fcJson.fact_checks || []) {
      let sc = 0;
      const kws: string[] = entry.keywords || [];
      for (const kw of kws) {
        const kwLow = kw.toLowerCase();
        const isShortSingle = !kwLow.includes(" ") && kwLow.length <= 4;
        const hitKw = isShortSingle
          ? new RegExp(`\\b${kwLow.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(claimLow)
          : claimLow.includes(kwLow);
        if (hitKw) sc += kwLow.includes(" ") ? 4 : 2.5;
        else if (expanded.has(normalizeToken(kwLow))) sc += 1.2;
      }
      const topicToks = String(entry.topic || "").split("_");
      for (const tt of topicToks) {
        if (tt.length > 2 && new RegExp(`\\b${tt.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(claimLow)) sc += 1;
      }
      if (sc >= 2.5) scored.push({ score: Number(sc.toFixed(2)), entry });
    }
    scored.sort((a, b) => b.score - a.score);
    const matched = scored.slice(0, 5).map((s) => ({
      relevance_score: s.score,
      id: s.entry.id,
      topic: s.entry.topic,
      verdict: s.entry.verdict,
      claim_myth: s.entry.claim_myth,
      verified_fact: s.entry.verified_fact,
      primary_sources: s.entry.primary_sources || [],
      as_of_date: s.entry.as_of_date
    }));

    let verdict = "NO_MATCHING_LEDGER_ENTRY_USE_SEARCH";
    if (
      citationAudit?.aba_formal_opinion_512_audit === "REQUIRES_ATTORNEY_CORRECTION" ||
      matched.some((m) => m.verdict === "FALSE" || m.verdict === "MISLEADING_OUTDATED")
    ) {
      verdict = "CLAIM_CONTRADICTED_OR_OUTDATED";
    } else if (matched.some((m) => m.verdict === "PARTIALLY_TRUE_NUANCED")) {
      verdict = "NUANCED_REQUIRES_CONTEXT";
    } else if (matched.some((m) => m.verdict === "TRUE")) {
      verdict = "CONSISTENT_WITH_PRIMARY_LAW";
    }

    const fcAbstain = verdict === "NO_MATCHING_LEDGER_ENTRY_USE_SEARCH";
    return {
      claim,
      as_of_date: asOf,
      verdict,
      matched_count: matched.length,
      matched_fact_checks: matched,
      citation_audit: citationAudit,
      confidence_calibration: {
        score_0_100: fcAbstain ? 25.0 : (matched.length ? 92.0 : 70.0),
        tier: fcAbstain ? "LOW_ABSTAIN_VERIFY_PRIMARY" : "HIGH_PRIMARY_VERIFIED",
        abstention_recommended: fcAbstain,
        human_advisory: fcAbstain
          ? "No verified entry matched in the 28-entry fact-check ledger. Run search_corpus and verify against primary official sources before concluding."
          : `Grounded against ${matched.length} verified fact-check ledger entry/entries and ABA 512 citation audit.`
      }
    };
  }

  if (name === "analyze_ai_case") {
    const scenario = String(args.issue_or_scenario || "").trim();
    const explicitTopic = args.topic ? String(args.topic).trim().toLowerCase() : null;
    const jurFilter = args.jurisdiction ? resolveCountryCode(String(args.jurisdiction)) : null;
    const scenLow = scenario.toLowerCase();

    const detectedTopics: string[] = [];
    if (explicitTopic && CASE_PLAYBOOKS[explicitTopic]) {
      detectedTopics.push(explicitTopic);
    }
    const topicScores: Array<[string, number]> = [];
    for (const [tKey, pb] of Object.entries(CASE_PLAYBOOKS)) {
      if (detectedTopics.includes(tKey)) continue;
      let sc = 0;
      for (const trig of pb.triggers) {
        if (scenLow.includes(trig)) sc += trig.includes(" ") ? 3 : 1.5;
      }
      if (sc > 0) topicScores.push([tKey, sc]);
    }
    topicScores.sort((a, b) => b[1] - a[1]);
    for (const [tKey] of topicScores.slice(0, 2)) detectedTopics.push(tKey);

    const casePaths = new Set<string>();
    const statutePaths = new Set<string>();
    const fcIds = new Set<string>();
    for (const tKey of detectedTopics) {
      const pb = CASE_PLAYBOOKS[tKey];
      if (!pb) continue;
      for (const c of pb.cases) casePaths.add(c);
      for (const s of pb.statutes) statutePaths.add(s);
      for (const f of pb.fact_checks) fcIds.add(f);
    }

    const [app, fcJson, bm25Res] = await Promise.all([
      fetchCorpusJson(env, "applicability.json"),
      fetchCorpusJson(env, "fact-checks.json"),
      executeTool(env, "search_corpus", { query: scenario, limit: 8 })
    ]);
    const rules: any[] = app?.rules || [];

    for (const h of bm25Res?.results || []) {
      if (h.jurisdiction === "caselaw" && casePaths.size < 6) casePaths.add(h.instrument_path);
      else if (h.jurisdiction !== "caselaw" && statutePaths.size < 5) statutePaths.add(h.instrument_path);
    }

    const enrichPath = (p: string) => {
      const inst = findInst(p);
      if (!inst) return null;
      const rule = rules.find((r: any) => r.instrument_path.toLowerCase() === inst.path.toLowerCase());
      const latestVer = resolveStage(inst, undefined);
      return {
        path: inst.path,
        short_title: inst.short_title,
        title: inst.title,
        jurisdiction: inst.jurisdiction,
        domain: inst.domain,
        procedural_or_legal_status: inst.status,
        country_codes: inst.country_codes || [],
        effective_date: rule?.entry_into_application || inst.in_force_date || null,
        penalty_ceiling: rule?.penalty_ceiling || null,
        bitemporal_note: rule?.scope_note || latestVer?.summary || "",
        source_url: latestVer?.source_url || ""
      };
    };

    const precedents = Array.from(casePaths).map(enrichPath).filter(Boolean) as any[];
    const statutes = Array.from(statutePaths).map(enrichPath).filter(Boolean) as any[];
    const matchedFactChecks = (fcJson?.fact_checks || []).filter((f: any) => fcIds.has(f.id));

    const excerpts: any[] = [];
    const excerptTargets = [...precedents.slice(0, 3), ...statutes.slice(0, 2)];
    for (const item of excerptTargets) {
      const inst = findInst(item.path);
      if (!inst) continue;
      const ver = resolveStage(inst, undefined);
      const res = await fetchProvisionAtStage(env, inst, ver, "articles/article-001.md");
      if (res.text) {
        excerpts.push({
          instrument_path: inst.path,
          short_title: inst.short_title,
          status: inst.status,
          provision: res.resolved,
          excerpt: extractBodyLines(res.text).join(" ").slice(0, 950)
        });
      }
    }

    const caseAbstain = precedents.length === 0;
    return {
      query: scenario,
      jurisdiction_filter: jurFilter,
      detected_topics: detectedTopics,
      precedents_count: precedents.length,
      precedents,
      governing_statutes: statutes,
      fact_checks: matchedFactChecks,
      primary_excerpts: excerpts,
      bm25_hits: (bm25Res?.results || []).slice(0, 5),
      confidence_calibration: {
        score_0_100: caseAbstain ? 20.0 : Number(Math.min(94.0, 58.0 + precedents.length * 6.0 + statutes.length * 3.0).toFixed(1)),
        tier: caseAbstain ? "LOW_ABSTAIN_VERIFY_PRIMARY" : (precedents.length >= 2 ? "HIGH_PRIMARY_VERIFIED" : "MODERATE_STRUCTURED_BRIEF"),
        abstention_recommended: caseAbstain,
        human_advisory: caseAbstain
          ? "No controlling or pending precedent matched in corpus. Abstain from inferring judicial outcomes and consult court dockets directly."
          : `Retrieved ${precedents.length} precedent(s) and ${statutes.length} governing statute(s). Distinguish binding appellate rulings from pending litigation.`
      },
      procedural_caution: "Distinguish binding appellate/CJEU/ICJ precedent ('binding_precedent') from trial-level rulings/settled disputes ('trial_ruling_or_settled') and active pre-merits cases ('pending_litigation')."
    };
  }

  if (name === "get_citation_graph") {
    const graph = (await fetchCorpusJson(env, "graph.json")) || { nodes: [], edges: [], recital_links: {} };
    const norm = String(args.instrument_path || "").replace(/^\/+|\/+$/g, "").toLowerCase();
    return {
      instrument_path: norm,
      outgoing_edges: graph.edges.filter((e: any) => e.source.toLowerCase() === norm),
      incoming_edges: graph.edges.filter((e: any) => e.target.toLowerCase() === norm),
      recital_to_article_links: (graph.recital_links || {})[norm] || []
    };
  }

  if (name === "get_provenance_audit") {
    const prov = (await fetchCorpusJson(env, "provenance.json")) || { stages: [] };
    const stages = args.instrument_path
      ? prov.stages.filter((s: any) => s.instrument_path.toLowerCase() === String(args.instrument_path).toLowerCase())
      : prov.stages;
    return { built_utc: prov.built_utc, stages_returned: stages.length, stages };
  }

  if (name === "get_policy_tracker_status") {
    const reg = (await fetchCorpusJson(env, "policy-tracker-registry.json")) || { regulations: [], by_status: {} };
    const rawCountry = args.country ? String(args.country).trim() : "";
    const cc = rawCountry ? resolveCountryCode(rawCountry) : null;
    const statusFilter = args.status ? String(args.status).trim().toLowerCase() : null;
    const lfFilter = args.legal_force ? String(args.legal_force).trim().toLowerCase() : null;
    const qFilter = args.query ? String(args.query).trim().toLowerCase() : null;
    const limit = Math.min(50, Math.max(1, Number(args.limit) || 20));

    const filtered = (reg.regulations || []).filter((r: any) => {
      if (cc && String(r.country_code || "").toLowerCase() !== cc && String(r.country || "").toLowerCase() !== rawCountry.toLowerCase()) {
        return false;
      }
      if (statusFilter && String(r.status || "").toLowerCase() !== statusFilter) return false;
      if (lfFilter && !String(r.legal_force || "").toLowerCase().includes(lfFilter)) return false;
      if (qFilter) {
        const hay = `${r.title || ""} ${r.description || ""} ${r.sub_jurisdiction || ""} ${r.country || ""} ${r.area || ""}`.toLowerCase();
        if (!hay.includes(qFilter)) return false;
      }
      return true;
    });

    filtered.sort((a: any, b: any) => (b.authority_score || 0) - (a.authority_score || 0) || String(b.date || "").localeCompare(String(a.date || "")));
    const matchedByStatus: Record<string, number> = {};
    for (const r of filtered) matchedByStatus[r.status] = (matchedByStatus[r.status] || 0) + 1;

    return {
      synced_utc: reg.synced_utc || null,
      total_registry_entries: reg.total_verified ?? (reg.regulations || []).length,
      unique_countries_tracked: reg.unique_countries || 0,
      global_by_status: reg.by_status || {},
      matched_count: filtered.length,
      matched_by_status: matchedByStatus,
      regulations: filtered.slice(0, limit)
    };
  }

  if (name === "compare_jurisdictions") {
    const rawInput = args.jurisdictions;
    const targets: string[] = Array.isArray(rawInput)
      ? rawInput.map((x: any) => String(x).trim()).filter(Boolean).slice(0, 6)
      : String(rawInput || "").split(",").map((x) => x.trim()).filter(Boolean).slice(0, 6);
    if (!targets.length) return { error: "Provide 2 to 6 jurisdictions to compare." };

    const asOf = args.as_of_date || new Date().toISOString().slice(0, 10);
    const topicNorm = args.topic ? String(args.topic).trim().toLowerCase() : null;
    const kwMap: Record<string, string[]> = {
      frontier_compute: ["frontier", "flop", "10^25", "10^26", "gpai", "raise", "sb 53", "basic act", "compute"],
      copyright: ["copyright", "fair use", "fair dealing", "tdm", "ross", "bartz", "ani", "gema", "getty"],
      deepfakes: ["deepfake", "ncii", "csam", "take it down", "likeness", "voice", "marking", "label"],
      data_centers: ["data center", "data centre", "eed", "pue", "enefg", "water", "nuclear", "ferc"],
      companions: ["companion", "chatbot", "sb 243", "garcia", "minor", "suicide"],
      ihl: ["geneva", "ihl", "autonomous weapon", "ccw", "tpnw", "rome statute", "article 36"]
    };
    const topicKws = topicNorm ? (kwMap[topicNorm] || [topicNorm]) : [];

    // Fetch shared registries ONCE (3 subrequests total even for 6 jurisdictions — zero Cloudflare subrequest risk!)
    const [app, ptReg] = await Promise.all([
      fetchCorpusJson(env, "applicability.json"),
      fetchCorpusJson(env, "policy-tracker-registry.json")
    ]);
    const rules: any[] = app?.rules || [];
    const ptAll: any[] = ptReg?.regulations || [];
    const allInsts: any[] = catalog.instruments || [];

    const matrix: any[] = [];
    for (const t of targets) {
      const cc = resolveCountryCode(t);
      const rawLow = t.toLowerCase();
      const directMatches = allInsts.filter((i: any) => {
        const codes: string[] = (i.country_codes || []).map((c: string) => c.toLowerCase());
        return codes.includes(cc) && cc !== "global";
      });
      const prim = directMatches.filter((i: any) => !["caselaw", "ihl", "un", "coe", "standards"].includes(i.jurisdiction));
      const multi = allInsts.filter((i: any) => {
        const codes: string[] = (i.country_codes || []).map((c: string) => c.toLowerCase());
        return ["un", "ihl", "coe", "standards"].includes(i.jurisdiction) && (codes.includes(cc) || codes.includes("global") || cc === "un" || cc === "ihl");
      });
      const cases = allInsts.filter((i: any) => {
        const codes: string[] = (i.country_codes || []).map((c: string) => c.toLowerCase());
        return i.jurisdiction === "caselaw" && (codes.includes(cc) || codes.includes("global") || cc === "caselaw");
      });
      const enrichLite = (inst: any) => {
        const rule = rules.find((r: any) => String(r.instrument_path || "").toLowerCase() === String(inst.path || "").toLowerCase());
        const latestVer = resolveStage(inst, undefined);
        return {
          path: inst.path,
          title: inst.title,
          short_title: inst.short_title,
          status: inst.status,
          effective_date: rule?.entry_into_application || inst.in_force_date || null,
          penalty_ceiling: rule?.penalty_ceiling || null,
          bitemporal_note: rule?.scope_note || latestVer?.summary || ""
        };
      };
      const primEnr = prim.map(enrichLite);
      const casesEnr = cases.map(enrichLite);
      const ptMatches = ptAll.filter((r: any) =>
        String(r.country_code || "").toLowerCase() === cc || String(r.country || "").toLowerCase() === rawLow
      );
      const ptByStatus: Record<string, number> = {};
      for (const r of ptMatches) ptByStatus[r.status] = (ptByStatus[r.status] || 0) + 1;

      const highlights = topicKws.length
        ? [...primEnr, ...casesEnr]
            .filter((it: any) => topicKws.some((k) => `${it.title || ""} ${it.short_title || ""} ${it.bitemporal_note || ""}`.toLowerCase().includes(k)))
            .slice(0, 6)
            .map((it: any) => ({ path: it.path, short_title: it.short_title, status: it.status, effective_date: it.effective_date }))
        : [];
      matrix.push({
        query: t,
        resolved_country_code: cc,
        primary_statutes_count: primEnr.length,
        primary_statutes: primEnr.slice(0, 8).map((s: any) => ({
          path: s.path, short_title: s.short_title, status: s.status, effective_date: s.effective_date, penalty_ceiling: s.penalty_ceiling
        })),
        policy_tracker_counts: ptByStatus,
        policy_tracker_total: ptMatches.length,
        caselaw_count: casesEnr.length,
        landmark_cases: casesEnr.slice(0, 6).map((c: any) => c.short_title),
        multilateral_count: multi.length,
        topic_highlights: highlights
      });
    }
    return { as_of_date: asOf, topic: topicNorm, jurisdictions_compared: matrix.length, matrix };
  }

  return { error: `Unknown tool: ${name}` };
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const corsHeaders = {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type, Authorization, Mcp-Session-Id",
      "X-Zero-Data-Retention": "true"
    };

    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders });

    if (url.pathname === "/health" || (url.pathname === "/" && request.method === "GET")) {
      return new Response(
        JSON.stringify({
          service: "lex-machina-edge-mcp",
          version: "8.0.0",
          transport: "streamable-http",
          tools_count: TOOLS_SPEC.length,
          prompts_count: PROMPTS_SPEC.length,
          resources_count: 12,
          rest_endpoints: [
            "/api/instruments",
            "/api/search",
            "/api/jurisdiction/:slug",
            "/api/provision",
            "/api/radar",
            "/api/fact-check",
            "/api/case-analysis",
            "/api/caselaw",
            "/api/policy-tracker",
            "/api/compare",
            "/api/agentic-report",
            "/api/self-heal"
          ],
          zero_data_retention: true,
          corpus: `${env.LEX_MACHINA_REPO || DEFAULT_REPO}@${env.LEX_MACHINA_BRANCH || DEFAULT_BRANCH}`
        }),
        { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } }
      );
    }

    if (url.pathname === "/mcp" && request.method === "GET") {
      return new Response(
        JSON.stringify({
          name: "lex-machina",
          version: "8.0.0",
          protocolVersion: "2025-03-26",
          transport: "streamable-http",
          tools: TOOLS_SPEC.map((t) => t.name),
          prompts: PROMPTS_SPEC.map((p) => p.name),
          zero_data_retention: true
        }),
        { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } }
      );
    }

    // Zero-friction public read-only REST JSON mirrors for browsers, SovDash & HTTP clients
    if (request.method === "GET" && url.pathname.startsWith("/api/")) {
      if (url.pathname === "/api/instruments") {
        const data = await executeTool(env, "list_instruments", {
          jurisdiction: url.searchParams.get("jurisdiction") || undefined,
          domain: url.searchParams.get("domain") || undefined,
          country: url.searchParams.get("country") || undefined
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/search") {
        const data = await executeTool(env, "search_corpus", {
          query: url.searchParams.get("q") || url.searchParams.get("query") || "",
          jurisdiction: url.searchParams.get("jurisdiction") || undefined,
          country: url.searchParams.get("country") || undefined,
          domain: url.searchParams.get("domain") || undefined,
          limit: url.searchParams.get("limit") ? Number(url.searchParams.get("limit")) : 20
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname.startsWith("/api/jurisdiction/")) {
        const slug = decodeURIComponent(url.pathname.slice("/api/jurisdiction/".length));
        const data = await executeTool(env, "get_jurisdiction_brief", {
          country_or_slug: slug,
          as_of_date: url.searchParams.get("as_of_date") || undefined
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/provision") {
        const data = await executeTool(env, "get_provision", {
          instrument_path: url.searchParams.get("instrument") || url.searchParams.get("instrument_path") || "",
          provision: url.searchParams.get("provision") || "1",
          as_of: url.searchParams.get("as_of") || undefined
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/radar") {
        const txt = (await fetchCorpusText(env, "monitor/radar-feed.json")) || "{}";
        return new Response(txt, { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/fact-check") {
        const data = await executeTool(env, "fact_check_legal_claim", {
          claim: url.searchParams.get("claim") || url.searchParams.get("q") || "",
          as_of_date: url.searchParams.get("as_of_date") || undefined
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/case-analysis") {
        const data = await executeTool(env, "analyze_ai_case", {
          issue_or_scenario: url.searchParams.get("q") || url.searchParams.get("scenario") || "",
          topic: url.searchParams.get("topic") || undefined,
          jurisdiction: url.searchParams.get("jurisdiction") || undefined
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/caselaw") {
        const data = await executeTool(env, "list_instruments", {
          jurisdiction: "caselaw",
          country: url.searchParams.get("country") || undefined
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/policy-tracker") {
        const data = await executeTool(env, "get_policy_tracker_status", {
          country: url.searchParams.get("country") || undefined,
          status: url.searchParams.get("status") || undefined,
          legal_force: url.searchParams.get("legal_force") || undefined,
          query: url.searchParams.get("q") || url.searchParams.get("query") || undefined,
          limit: url.searchParams.get("limit") ? Number(url.searchParams.get("limit")) : 20
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/compare") {
        const data = await executeTool(env, "compare_jurisdictions", {
          jurisdictions: url.searchParams.get("jurisdictions") || "",
          topic: url.searchParams.get("topic") || undefined,
          as_of_date: url.searchParams.get("as_of_date") || undefined
        });
        return new Response(JSON.stringify(data), { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/agentic-report") {
        const txt = (await fetchCorpusText(env, "monitor/agentic-improvement-report.json")) || "{}";
        return new Response(txt, { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
      if (url.pathname === "/api/self-heal") {
        const txt = (await fetchCorpusText(env, "monitor/self-heal-ledger.json")) || "{}";
        return new Response(txt, { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } });
      }
    }

    if (url.pathname === "/mcp" && request.method === "POST") {
      if (env.ENTERPRISE_API_KEY && (request.headers.get("Authorization") || "") !== `Bearer ${env.ENTERPRISE_API_KEY}`) {
        return new Response(JSON.stringify({ error: "Unauthorized" }), { status: 401, headers: corsHeaders });
      }

      const body = (await request.json()) as JsonRpcRequest;
      let result: any;

      if (body.method === "initialize") {
        result = {
          protocolVersion: "2025-03-26",
          capabilities: { tools: {}, resources: {}, prompts: {} },
          serverInfo: { name: "lex-machina", version: "8.0.0" }
        };
      } else if (body.method === "notifications/initialized" || body.method === "ping") {
        result = { ok: true };
      } else if (body.method === "tools/list") {
        result = { tools: TOOLS_SPEC };
      } else if (body.method === "tools/call") {
        const payload = await executeTool(env, body.params?.name, body.params?.arguments || {});
        result = { content: [{ type: "text", text: JSON.stringify(payload, null, 2) }] };
      } else if (body.method === "resources/list") {
        result = {
          resources: [
            { uri: "lex://provenance", name: "SHA-256 Provenance Manifest", mimeType: "application/json" },
            { uri: "lex://applicability", name: "Bitemporal Enforceability Schedule", mimeType: "application/json" },
            { uri: "lex://concordance", name: "4-Column Article Concordance", mimeType: "application/json" },
            { uri: "lex://eval-scorecard", name: "LexMachina-Eval Empirical Scorecard", mimeType: "application/json" },
            { uri: "lex://regulatory-radar", name: "Official Regulatory Discovery Radar Feed", mimeType: "application/json" },
            { uri: "lex://drift-audit", name: "Upstream Primary-Source SHA-256 Drift Audit", mimeType: "application/json" },
            { uri: "lex://flywheel-status", name: "Self-Learning Hallucination Flywheel Status", mimeType: "application/json" },
            { uri: "lex://fact-checks", name: "Primary-Source Legal Fact-Check Ledger (28 Entries)", mimeType: "application/json" },
            { uri: "lex://policy-tracker", name: "Global AI Policy Tracker Verified Registry (106 Countries)", mimeType: "application/json" },
            { uri: "lex://autonomous-engine", name: "Autonomous Self-Updating Engine Audit Report", mimeType: "application/json" },
            { uri: "lex://agentic-engine", name: "Closed-Loop Self-Improving Agentic Engine Report (Health & MRR@5)", mimeType: "application/json" },
            { uri: "lex://self-heal-ledger", name: "Autonomous Link Self-Healing & Wayback Mirror Ledger", mimeType: "application/json" }
          ]
        };
      } else if (body.method === "resources/read") {
        const uri = String(body.params?.uri || "");
        const map: Record<string, string> = {
          "lex://provenance": "provenance.json",
          "lex://applicability": "applicability.json",
          "lex://concordance": "concordance.json",
          "lex://eval-scorecard": "eval-scorecard.json",
          "lex://regulatory-radar": "monitor/radar-feed.json",
          "lex://drift-audit": "monitor/drift-audit.json",
          "lex://flywheel-status": "monitor/flywheel-status.json",
          "lex://fact-checks": "fact-checks.json",
          "lex://policy-tracker": "policy-tracker-registry.json",
          "lex://autonomous-engine": "monitor/autonomous-engine-report.json",
          "lex://agentic-engine": "monitor/agentic-improvement-report.json",
          "lex://self-heal-ledger": "monitor/self-heal-ledger.json"
        };
        const file = map[uri];
        const text = file ? await fetchCorpusText(env, file) : null;
        result = { contents: [{ uri, mimeType: "application/json", text: text || "{}" }] };
      } else if (body.method === "prompts/list") {
        result = { prompts: PROMPTS_SPEC };
      } else if (body.method === "prompts/get") {
        const pname = String(body.params?.name || "");
        const pargs = body.params?.arguments || {};
        const promptText =
          pname === "audit_ai_system"
            ? `Audit AI system (${pargs.system_description || ""}) as of ${pargs.deployment_date || "2026-11-23"} using get_provision, check_applicability (Digital Omnibus 2026/1744), and verify_citations.`
            : pname === "travaux_redline"
            ? `Perform CJEU travaux preparatoires analysis on ${pargs.instrument_path || "eu/ai-act"} ${pargs.provision || "articles/article-005.md"} using blame_provision, diff_provisions, get_citation_graph, and verify_citations.`
            : pname === "cjeu_precedent_brief"
            ? `Synthesize binding CJEU case law (SCHUFA C-634/21, Schrems II C-311/18, Meta C-252/21, La Quadrature du Net C-511/18) for: ${pargs.legal_issue || ""} using search_corpus, get_provision, get_citation_graph, and verify_citations.`
            : `Perform an Additional Protocol I Article 36, ICJ Nuclear Weapons Opinion & UN CCW LAWS legal weapons review on ${pargs.weapons_system_description || ""} using get_provision and verify_citations.`;
        result = { messages: [{ role: "user", content: { type: "text", text: promptText } }] };
      } else {
        return new Response(
          JSON.stringify({ jsonrpc: "2.0", id: body.id ?? null, error: { code: -32601, message: "Method not found" } }),
          { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } }
        );
      }

      return new Response(
        JSON.stringify({ jsonrpc: "2.0", id: body.id ?? null, result }),
        { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } }
      );
    }

    return new Response("Not Found", { status: 404, headers: corsHeaders });
  }
};
