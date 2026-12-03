# Scientific, Ethical, and Legal Compliance (`mfnd-ptbr-factcheck-scrape`)

This document defines the governance regime for `mfnd-ptbr-factcheck-scrape` as **Layer L0** of the **MFND-PTBR** ecosystem.

---

## 1. Governance Principles

1. **Open-Source Code, Layered Data:** All collection, parsing, validation, and export code is open-source under the [MIT License](../LICENSE). Extracted data follows a strict **three-tier** regime (see [ADR-0004](adr/0004-three-tier-data-governance-and-dual-export.md)):
   - **Tier 1 (`tier=open` — public):**
     - L0 open index (`factcheck-scrape export-frame --tier open`): `item_id`, `agency_id`, `canonical_url`, `published_at`, `collected_at`, `rating_raw`, `verdict_l2`, `verdict_source_status`, `claim_source`, `claim_is_title_duplicate`, `youtube_video_ids`, `media_clues`, `raw_sha256`, `schema_version`, `manifest.json`, and `datacard.md`.
   - **Tier 2a (Restricted under academic DUA):** `claim_reviewed_raw` when an agency's license restricts open redistribution.
   - **Tier 3 (`tier=internal` — never published):** `body_full`, `body`, `summary`, `author`, and raw HTML snapshots (`data/raw/*.html.gz`).
2. **Third-Party Terms & User Responsibility:** The pipeline enforces conservative crawling defaults (`ROBOTSTXT_OBEY = True`, rate limiting, and `AutoThrottle`) and restricts public releases (`tier=open`) to identifiers, standardized labels, and hashes. Because publisher terms vary by site and evolve over time, this repository provides no legal warranty regarding third-party Terms of Use; users remain responsible for reviewing applicable terms and laws for their jurisdiction and research context.
3. **Default `robots.txt` Respect & Identification:** `ROBOTSTXT_OBEY = True` is the default in `runner.py` (disabled only via opt-in `--ignore-robots` with explicit logging), alongside conservative `DOWNLOAD_DELAY`, `AUTOTHROTTLE_ENABLED = True`, and configurable `FACTCHECK_USER_AGENT`.
4. **Opt-In Anti-Bot (`scrapling`):** The `[scrapling]` extra is not part of the default installation and remains isolated per spider when explicitly configured.

---

## 2. Legal & Ethical Framework (Brazil)

- **Copyright (Lei nº 9.610/1998 — LDA):** Full journalistic texts (`body_full`) and raw HTML belong to their respective agencies and are **excluded** from `tier=open`.
- **Personal Data Protection (LGPD — Lei nº 13.709/2018):** `author` (journalist/fact-checker names) and personal identifiers are excluded from `OPEN_TIER_FIELDS`.
- **Research Ethics (CEP/CONEP — Resolução CNS nº 510/2016):** The open core of pre-existing fact-checks and public metadata is submitted to the institutional ethics committee (CEP); the project does not self-declare exemption.

---

## 3. Compliance Matrix for the 10 Active `pt_BR` Agencies

| `spider` (`name`) | `agency_id` | Discovery | `ClaimReview` | `robots.txt` (default) | `body_full` Tier | Anti-Bot Risk |
|---|---|---|---|---|---|---|
| `afp_checamos` | `afp_checamos` | HTML + Drupal AJAX | Yes | `ROBOTSTXT_OBEY=True` | `tier=internal` | Low/Medium |
| `agencia_lupa` | `agencia_lupa` | HTML `/checagem/` | Yes | `ROBOTSTXT_OBEY=True` | `tier=internal` | Low |
| `aos_fatos` | `aos_fatos` | HTML `?formato=checagem` | Yes | `ROBOTSTXT_OBEY=True` | `tier=internal` | Low |
| `boatos_org` | `boatos_org` | Annual XML sitemaps | No | `ROBOTSTXT_OBEY=True` | `tier=internal` | Low |
| `e_farsas` | `e_farsas` | HTML listing | Partial | `ROBOTSTXT_OBEY=True` | `tier=internal` | Low |
| `estadao_verifica` | `estadao_verifica` | Arc XML sitemap | Yes | `ROBOTSTXT_OBEY=True` | `tier=internal` | Low |
| `g1_fato_ou_fake` | `g1_fato_ou_fake` | Globo XML sitemap | No | `ROBOTSTXT_OBEY=True` | `tier=internal` | Low |
| `projeto_comprova` | `projeto_comprova` | HTML listing | Yes | `ROBOTSTXT_OBEY=True` | `tier=internal` | Low |
| `reuters_fact_check` | `reuters` | HTML + PF API | Yes | `ROBOTSTXT_OBEY=True` | `tier=internal` | **High** (Cloudflare; opt-in `scrapling`) |
| `uol_confere` | `uol_confere` | HTML + Service + Sitemap | Yes | `ROBOTSTXT_OBEY=True` | `tier=internal` | Medium |

> The 3 `pt_PT` agencies (`observador`, `poligrafo`, `publico`) remain disabled (`enabled = False`) since 2026-11-06.

---

## 4. Takedown and Contact Policy

Requests for URL removal or attribution corrections should be submitted via GitHub Issues on the public repository, resulting in exclusion from subsequent append-only `export-frame` releases and a note in `datacard.md`.
