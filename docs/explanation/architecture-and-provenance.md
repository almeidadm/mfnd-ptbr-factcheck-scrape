# Architecture & Provenance

This document explains *why* `mfnd-ptbr-factcheck-scrape` is structured as a decoupled, deterministic Layer L0 pipeline.

---

## 1. L0 Purity (Topic-Agnostic & LLM-Free)

Keeping Layer L0 free of LLMs and thematic filters ensures:
- **Reproducibility:** Parsing depends only on HTML/JSON-LD inputs and deterministic code (`parser_version`, `git_commit`, `raw_sha256`).
- **Separation of concerns:** Downstream layers (`claim-extraction`, topic classifiers, YouTube discovery) can evolve independently without re-crawling agency websites.

---

## 2. Decoupled `Fetcher → RawArchive → DeterministicParser`

In v1, discarding raw HTML meant any selector bug or schema change required a full re-crawl. In v2.0.0:
- `RawArchive` (`src/factcheck_scrape/raw_archive.py`) stores immutable `.html.gz` + `.meta.json` envelopes keyed by `item_id` and `raw_sha256[:12]`.
- `factcheck-scrape reparse --from-raw` (`src/factcheck_scrape/reparser.py`) reconstructs `HtmlResponse` objects offline, enabling deterministic re-parsing.

---

## 3. Full-Text Extraction & Provenance Invariants

- **Full body (`xpath("string(.)")`):** `extract_body_with_source()` (`src/factcheck_scrape/spiders/helpers/claimreview.py`) extracts text across nested inline tags (`<a>`, `<strong>`, `<em>`) while excluding `nav`, `aside`, `footer`, `script`, and `style`, recording `body_source` (`jsonld_articleBody`, `html_container`, `none`).
- **No silent `claim = title`:** `extract_claim_with_source()` (`src/factcheck_scrape/spiders/base.py`) never copies `title` silently into `claim_reviewed_raw`. `claim_source` and `claim_is_title_duplicate` make claim provenance explicit.

---

## 4. Concurrency Safety & Deduplication

- **`RunWriter` (`src/factcheck_scrape/storage.py`):** Under `run --spider all`, up to 4 spider subprocesses share a `run_id`. `write_item()` uses `fcntl.flock` exclusive advisory locks so JSONL lines never interleave, and `update_run()` uses `run.json.lock` + atomic temp-file rename.
- **`DedupeStore` (`src/factcheck_scrape/dedupe.py`):** Uses SQLite in `WAL` mode (`seen_<agency_id>.db`), supporting `incremental` mode (skip seen) and `backfill` mode (re-collect items missing `body_full` or with `schema_version < "2.0.0"`).
