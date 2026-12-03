# ADR-0001: Restrict Active Collection Scope to 10 `pt_BR` Agencies

- **Status:** Accepted
- **Date:** 2026-11-06 (consolidated in `v2.0.0`, 2026-12-02)

## Context and Problem Statement

Historical crawls included 13 fact-checking agencies: 10 targeting Brazilian Portuguese (`pt_BR`) and 3 targeting European Portuguese (`pt_PT`: `observador`, `poligrafo`, `publico`). Including `pt_PT` sources introduced lexical, institutional, and jurisdictional noise into Brazilian misinformation datasets.

## Decision

Declaratively disable the 3 `pt_PT` spiders (`enabled = False` on `ObservadorSpider`, `PoligrafoSpider`, and `PublicoSpider`), restricting `factcheck-scrape list` and `run --spider all` to the **10 active `pt_BR` agencies**.

## Consequences

- **Positive:** Clean `pt_BR` corpus without ad-hoc post-hoc filtering; disabled spiders remain in the repository for historical reference.
- **Negative:** Running `factcheck-scrape run --spider observador` raises `ValueError` ("Spider disabled").
