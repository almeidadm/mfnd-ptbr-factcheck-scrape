# ADR-0002: Decoupled `RawArchive` and Offline Deterministic Re-Parsing

- **Status:** Accepted
- **Date:** 2026-12-02

## Context and Problem Statement

In v1, raw HTML was discarded after scraping. Any selector bug, text truncation, or schema evolution required re-crawling live agency websites, risking 404/410 link rot and unnecessary load on publishers.

## Decision

Introduce `RawArchive` (`src/factcheck_scrape/raw_archive.py`) to store immutable `.html.gz` + `.meta.json` envelopes under `data/raw/`, and add `factcheck-scrape reparse --from-raw` (`src/factcheck_scrape/reparser.py`) to re-run `parse_article` offline.

## Consequences

- **Positive:** 100% offline reproducibility for parser fixes and `verdict_map_v1.json` updates; `raw_sha256` links every parsed item to its exact HTML snapshot.
- **Negative:** Increases local `tier=internal` disk usage for compressed HTML archives.
