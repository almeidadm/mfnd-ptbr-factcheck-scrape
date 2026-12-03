# Changelog

All notable changes to `mfnd-ptbr-factcheck-scrape` are documented in this file.

The format is based on [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
- Automated documentation and quality CI gates (`scripts/check_docs.py` + `docs-gates` job in `.github/workflows/ci.yml`): Markdown links/anchors, `docs/schema.json` freshness, `pytest --doctest-modules src/`, 100% AST public docstring coverage, `CITATION.cff` validation, and PR docs co-change gate.
- Complete repository documentation architecture under `docs/` following Diátaxis (tutorials, how-to guides, reference, explanation), C4 Model (`docs/architecture/c4.md`), and MADR ADRs (`docs/adr/0001`–`0005`).
- `CONTRIBUTING.md`, `CHANGELOG.md`, and `CITATION.cff`.
- `AGENTS.md` updated and audited against current repository paths and CLI contracts.

### Fixed
- Added `boatos_org` and `e_farsas` cron entries (defaulting to `enabled: false`) to `configs/schedule.yaml` so all 10 active `pt_BR` spiders are covered.
- Replaced internal `RDP-002`/`RDP-004` references in `src/factcheck_scrape/exporter.py` (`datacard.md`) with public `ADR-0001`, `ADR-0004`, and `docs/COMPLIANCE.md` references.
- Aligned package version in `pyproject.toml`, `src/factcheck_scrape/__init__.py`, and `uv.lock` to `2.0.0` (matching `CITATION.cff` and `schema_version`).
- `factcheck-scrape run --spider all` (`src/factcheck_scrape/cli.py`, `src/factcheck_scrape/runner.py`) now forwards `--max-items` and `--ignore-robots` to each spider subprocess.
- `ExpectationSuite` (`src/factcheck_scrape/expectations.py`) now parses and enforces per-agency `agency_overrides` thresholds from `configs/expectations_v2.yaml`.

### Changed
- Rewrote `README.md` and `docs/COMPLIANCE.md` in English to match public repository language standards.
- Replaced legacy `docs/spiders.md` with v2.0.0 `docs/reference/spiders.md`.

---

## [2.0.0] - 2026-12-02

### Added
- Initial public release of `mfnd-ptbr-factcheck-scrape` as the pure **Layer L0** (topic-agnostic, LLM-free) of the MFND-PTBR ecosystem.
- `FactCheckItem` schema `v2.0.0` (`src/factcheck_scrape/schema.py`) with explicit provenance fields (`body_source`, `claim_source`, `claim_is_title_duplicate`, `spider_claim_policy`, `verdict_source_status`, `raw_sha256`, `parser_version`, `git_commit`).
- `RawArchive` (`src/factcheck_scrape/raw_archive.py`) for append-only `.html.gz` + `.meta.json` snapshots.
- Offline deterministic re-parsing via `factcheck-scrape reparse --from-raw`.
- Declarative 4-level `verdict_l2` mapping (`verdadeiro`, `enganoso_misto`, `falso`, `nei`) in `src/factcheck_scrape/verdict_map_v1.json`.
- Deterministic extraction of `cited_urls` (including `youtube_video_id` normalization) and `media_clues` (`src/factcheck_scrape/multimodal.py`).
- Declarative 9-expectation quality gate (`ExpectationSuite` + `configs/expectations_v2.yaml`) exposed via `factcheck-scrape validate --strict`.
- Per-spider quality metrics and SLA evaluation via `factcheck-scrape quality --strict`.
- Dual-tier `export-frame` (`tier=open` vs. `tier=internal`) generating `items.jsonl`, `manifest.json` (SHA-256), and `datacard.md`.
- SQLite `DedupeStore` v2 supporting `incremental` and `backfill` modes.
- Support for 10 active `pt_BR` fact-checking agencies (`observador`, `poligrafo`, `publico` declaratively disabled with `enabled = False`).
