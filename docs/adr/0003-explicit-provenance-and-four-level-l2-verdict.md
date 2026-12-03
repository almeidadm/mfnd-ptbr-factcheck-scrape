# ADR-0003: Explicit Claim/Body Provenance and 4-Level `verdict_l2` Taxonomy

- **Status:** Accepted
- **Date:** 2026-12-02

## Context and Problem Statement

In v1, `claim` silently fell back to `title` when `ClaimReview` was absent, `extract_body()` truncated inline tags via `p::text`, and `verdict` mixed structured JSON-LD labels with regex heuristics.

## Decision

1. Never copy `title` silently into `claim_reviewed_raw`; track `claim_source` and `claim_is_title_duplicate`.
2. Extract full body text via `xpath("string(.)")` in `extract_body_with_source()` and record `body_source`.
3. Separate `rating_raw` from standardized 4-level `verdict_l2` (`verdadeiro`, `enganoso_misto`, `falso`, `nei`) via declarative `verdict_map_v1.json`, recording `verdict_source_status`.

## Consequences

- **Positive:** Downstream consumers can filter by provenance without guessing whether a claim or verdict was structured or inferred.
- **Negative:** Adds provenance fields to `FactCheckItem` (`schema_version = "2.0.0"`).
