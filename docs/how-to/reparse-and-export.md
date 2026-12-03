# How-To: Re-Parse Offline, Validate, and Export

This guide explains how to re-parse archived HTML snapshots offline, run quality gates and reports, and export immutable `tier=open` or `tier=internal` releases.

---

## 1. Re-Parse Offline from `RawArchive`

Whenever parser logic or `verdict_map_v1.json` is updated, re-process archived `.html.gz` snapshots without touching the network:

```bash
# Re-parse all agencies
factcheck-scrape reparse --from-raw

# Re-parse a single agency with an explicit run_id
factcheck-scrape reparse --from-raw --agency agencia_lupa --run-id reparse-lupa-v2
```

`reparse_from_raw()` (`src/factcheck_scrape/reparser.py`) iterates over `data/raw/`, builds offline `HtmlResponse` objects, runs `spider.parse_article(response)`, and writes validated items through `TextCleanupPipeline` and `FactCheckPipeline` in `backfill` mode.

---

## 2. Run Quality Gates and Reports

### Schema & Expectation Gate (`validate`)

```bash
factcheck-scrape validate --strict --json --report-out validation_report.json
```

- Evaluates all 9 expectations in `ExpectationSuite` (`configs/expectations_v2.yaml`).
- With `--strict`, exits with code `1` if any expectation with `severity == "error"` fails.

### Per-Spider Quality & SLAs (`quality`)

```bash
factcheck-scrape quality --strict
```

- Computes `body_full_rate`, `verdict_l2_fill_rate`, `claim_title_dup_rate`, `cited_urls_rate`, and `youtube_links_count` per spider.
- With `--strict`, exits with code `1` if any spider violates `min_body_full_rate` (`0.95`) or `min_verdict_l2_rate` (`0.90`).

### Run Summary (`report`)

```bash
factcheck-scrape report --count 3
```

---

## 3. Export Dual-Tier Snapshots (`export-frame`)

Export an append-only, deduplicated snapshot across all runs in `data/runs/`:

```bash
# Public tier (excludes body_full, body, summary, claim_reviewed_raw, author, raw HTML)
factcheck-scrape export-frame --tier open --version frame_v2_20261202

# Internal tier (full FactCheckItem v2.0.0 records; never publish externally)
factcheck-scrape export-frame --tier internal --version frame_v2_20261202
```

Each export writes to `data/exports/<version>_<tier>/` (or `--out-dir`) and is **append-only**: if the target directory already exists, `export_frame()` raises `FileExistsError`. The generated `datacard.md` records governance provenance referencing `ADR-0001`, `ADR-0004`, and `docs/COMPLIANCE.md`.

### Verify Checksums

```bash
cd data/exports/frame_v2_20261202_open
python3 -c "
import hashlib, json
from pathlib import Path
m = json.loads(Path('manifest.json').read_text())
for fname, expected in m['artifacts'].items():
    actual = hashlib.sha256(Path(fname).read_bytes()).hexdigest()
    assert actual == expected, f'Mismatch on {fname}'
print('All SHA-256 checksums verified.')
"
```
