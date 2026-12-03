# ADR-0005: Declarative `ExpectationSuite` Quality Gate and Opt-In `scrapling`

- **Status:** Accepted
- **Date:** 2026-12-02

## Context and Problem Statement

Silent parsing regressions (mojibake, HTML residue, missing `body_full`, or broken `verdict_l2` mappings) can corrupt downstream datasets. Meanwhile, some agencies (e.g., Reuters) employ Cloudflare challenges that require stealth browser fallback.

## Decision

1. Implement a declarative 9-check `ExpectationSuite` (`src/factcheck_scrape/expectations.py` + `configs/expectations_v2.yaml`) exposed via `factcheck-scrape validate --strict`.
2. Keep `ROBOTSTXT_OBEY = True` by default and isolate `scrapling` as an optional extra (`pip install -e ".[scrapling]"`), triggered only when explicitly enabled per request.

## Consequences

- **Positive:** Automated CI and CLI quality gates catch schema/completeness regressions early; core installation remains lightweight and polite by default.
- **Negative:** `reuters_fact_check` requires the optional `[scrapling]` extra when Cloudflare blocks standard HTTP requests.
