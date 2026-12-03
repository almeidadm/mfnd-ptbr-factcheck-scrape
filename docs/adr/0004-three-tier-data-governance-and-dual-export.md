# ADR-0004: Three-Tier Data Governance and Dual-Tier `export-frame`

- **Status:** Accepted
- **Date:** 2026-12-02

## Context and Problem Statement

Fact-checking articles are protected by Brazilian Copyright Law (Lei nº 9.610/1998) and may contain journalist names (`author`) subject to LGPD (Lei nº 13.709/2018). Publishing full article bodies or raw HTML openly is legally and ethically inappropriate.

## Decision

Enforce a three-tier data governance model (`docs/COMPLIANCE.md`) and implement `factcheck-scrape export-frame --tier open|internal` (`src/factcheck_scrape/exporter.py`). Public `tier=open` exports emit only `OPEN_TIER_FIELDS` + `youtube_video_ids` + `manifest.json` (SHA-256) + `datacard.md`, excluding `body_full`, `body`, `summary`, `claim_reviewed_raw`, `author`, and raw HTML.

## Consequences

- **Positive:** Enables open scientific verification of identifiers, hashes, and `verdict_l2` distributions without redistributing copyrighted article text.
- **Negative:** External researchers needing `body_full` must re-fetch canonical URLs or request restricted academic access where applicable.
