# How-To: Collect and Backfill

This guide covers running single-spider and parallel collections, choosing between `incremental` and `backfill` modes, scheduling recurring runs, and enabling opt-in `scrapling` fallback.

---

## Single-Spider Collection

Run a specific active spider:

```bash
factcheck-scrape run --spider agencia_lupa --max-items 20
```

Set a custom `User-Agent` via environment variable:

```bash
FACTCHECK_USER_AGENT="MyResearchBot/1.0 (+contact@example.org)" \
  factcheck-scrape run --spider aos_fatos --max-items 20
```

To opt out of `robots.txt` for a single-spider run (logged explicitly):

```bash
factcheck-scrape run --spider agencia_lupa --ignore-robots --max-items 10
```

---

## Parallel Collection (`--spider all`)

Run all 10 active `pt_BR` spiders in parallel using `ProcessPoolExecutor` (default `MAX_PARALLEL_SPIDERS = 4`):

```bash
factcheck-scrape run --spider all --max-parallel 4
```

> **Known CLI Caveat (`src/factcheck_scrape/cli.py:225-234`):** When `--spider all` is used, `--max-items` and `--ignore-robots` are **not** forwarded to `run_all_spiders()`. Use single-spider invocations when you need `--max-items` or `--ignore-robots`.

---

## Incremental vs. Backfill Modes

`DedupeStore` (`src/factcheck_scrape/dedupe.py`) supports two modes via `--mode`:

1. **`incremental` (default):** Skips any `canonical_url` whose `item_id` already exists in `data/state/seen_<agency_id>.db`.
2. **`backfill`:** Re-collects items whose stored `schema_version` is missing or `< "2.0.0"`, or where `has_body_full == 0`, updating the SQLite record with `INSERT OR REPLACE`.
3. **`--ignore-existing-seen-state`:** Bypasses the SQLite `seen` table lookup entirely (useful for full re-crawls into a fresh run).

Example backfill run:

```bash
factcheck-scrape run --spider all --mode backfill
```

---

## Scheduling Recurring Runs

Edit `configs/schedule.yaml` to enable the desired jobs (`enabled: true`) and start the blocking APScheduler process:

```bash
factcheck-scrape schedule --config configs/schedule.yaml --data-dir data
```

> **Note:** `configs/schedule.yaml` currently lists 8 of the 10 active spiders (`boatos_org` and `e_farsas` are omitted), and all jobs default to `enabled: false`.

---

## Opt-In `scrapling` Fallback (Cloudflare-Protected Sites)

Some agencies (notably `reuters_fact_check`) use aggressive anti-bot protection. `scrapling` is **not** installed by default:

```bash
uv pip install -e ".[scrapling]"
```

When installed, `ScraplingFallbackMiddleware` (`src/factcheck_scrape/middlewares.py`) automatically intercepts blocked responses (`403`, `429`, `503`, or Cloudflare markers) **only** for requests where `request.meta["scrapling"]["enabled"]` is `True`.
