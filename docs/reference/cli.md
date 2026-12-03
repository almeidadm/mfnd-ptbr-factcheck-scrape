# CLI Reference (`factcheck-scrape`)

Entrypoint: `factcheck_scrape.cli:main` ([`src/factcheck_scrape/cli.py`](../../src/factcheck_scrape/cli.py)).

---

## Subcommands Overview

| Subcommand | Purpose | Exit Codes |
|---|---|---|
| `list` | List active (`enabled = True`) spiders | `0` |
| `run` | Execute one spider or all active spiders | `0` (or `1` on invalid spider name) |
| `schedule` | Start blocking APScheduler cron runner | `0` (runs until interrupted) |
| `reparse` | Re-parse archived raw HTML offline | `0` |
| `validate` | Evaluate `ExpectationSuite` quality gate | `0` (`1` if `--strict` fails) |
| `quality` | Compute per-spider quality metrics & SLAs | `0` (`1` if `--strict` violates SLAs) |
| `report` | Summarize recent runs | `0` |
| `export-frame` | Export immutable `open` or `internal` snapshot | `0` (`FileExistsError` if target exists) |

---

## `factcheck-scrape list`

Lists all active spiders (`enabled = True`) sorted alphabetically.

- `--data-dir` (`str`, default: `"data"`): Data directory.

---

## `factcheck-scrape run`

Runs a single spider or all active spiders in parallel (`src/factcheck_scrape/cli.py:22-54,222-245`).

| Option | Type | Default | Description |
|---|---|---|---|
| `--spider` | `str` | *(required)* | Spider `name` or `"all"` |
| `--data-dir` | `str` | `"data"` | Base data directory |
| `--run-id` | `str` | `None` | Explicit run ID (auto-generated UTC+hex if omitted) |
| `--ignore-existing-seen-state` | `flag` | `False` | Bypass SQLite `seen_<agency_id>.db` lookup |
| `--max-parallel` | `int` | `None` (`4` in `runner.py`) | Max parallel subprocesses when `--spider all` |
| `--mode` | `incremental \| backfill` | `"incremental"` | Deduplication mode |
| `--ignore-robots` | `flag` | `False` | Disable `ROBOTSTXT_OBEY` (opt-in) |
| `--max-items` | `int` | `None` | `CLOSESPIDER_ITEMCOUNT` limit per spider |

> **Known Caveat (`src/factcheck_scrape/cli.py:225-234`):** When `--spider all` is passed, `--max-items` and `--ignore-robots` are **not** forwarded to `run_all_spiders()`.

---

## `factcheck-scrape schedule`

Starts `BlockingScheduler` from `configs/schedule.yaml` (`src/factcheck_scrape/cli.py:55-61`).

- `--config` (`str`, default: `"configs/schedule.yaml"`): YAML schedule file.
- `--data-dir` (`str`, default: `"data"`): Base data directory.

---

## `factcheck-scrape reparse`

Re-parses archived `.html.gz` snapshots offline (`src/factcheck_scrape/cli.py:78-83`).

- `--from-raw` (`flag`, **required**): Confirms offline re-parse mode.
- `--data-dir` (`str`, default: `"data"`): Base data directory.
- `--agency` (`str`, default: `None`): Filter by `agency_id`.
- `--run-id` (`str`, default: `None`): Explicit run ID (defaults to `reparse-<generated_id>`).

Outputs JSON summary (`run_id`, `processed`, `stored`, `errors`) to stdout.

---

## `factcheck-scrape validate`

Evaluates `ExpectationSuite` against a run's `items.jsonl` (`src/factcheck_scrape/cli.py:90-96`).

- `--data-dir` (`str`, default: `"data"`): Base data directory.
- `--run-id` (`str`, default: `None`): Target run ID (defaults to latest run in `data/runs/`).
- `--suite` (`str`, default: `None`): Path to expectations YAML (defaults to `configs/expectations_v2.yaml`).
- `--strict` (`flag`, default: `False`): Exit with code `1` if `report.success` is `False`.
- `--json` (`flag`, default: `False`): Print JSON report instead of formatted text.
- `--report-out` (`str`, default: `None`): Write JSON report to file.

---

## `factcheck-scrape quality`

Computes per-spider `SpiderQuality` metrics (`src/factcheck_scrape/cli.py:66-76`).

- `--data-dir` (`str`, default: `"data"`): Base data directory.
- `--run-id` (`str`, default: `None`): Target run ID (defaults to latest run).
- `--json` (`flag`, default: `False`): Print JSON instead of formatted table.
- `--strict` (`flag`, default: `False`): Evaluate `evaluate_slas()` (`min_body_full_rate=0.95`, `min_verdict_l2_rate=0.90`); prints `SLA VIOLATION:` to stderr and exits with code `1` on violation.

---

## `factcheck-scrape report`

Summarizes recent runs from `data/runs/*/run.json` (`src/factcheck_scrape/cli.py:98-105`).

- `--data-dir` (`str`, default: `"data"`): Base data directory.
- `--count` (`int`, default: `1`): Number of recent runs to include.
- `--json` (`flag`, default: `False`): Print JSON instead of formatted text.

---

## `factcheck-scrape export-frame`

Exports an immutable, deduplicated snapshot (`src/factcheck_scrape/cli.py:84-89`).

- `--tier` (`open | internal`, **required**): Access tier.
- `--version` (`str`, **required**): Release version label (e.g., `frame_v2_20261202`).
- `--data-dir` (`str`, default: `"data"`): Base data directory.
- `--out-dir` (`str`, default: `None`): Output root (defaults to `<data_dir>/exports`).

Outputs `manifest.json` to stdout.
