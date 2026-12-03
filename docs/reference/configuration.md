# Configuration Reference

---

## 1. Scrapy Settings (`build_settings()`)

Configured in [`src/factcheck_scrape/runner.py:23-85`](../../src/factcheck_scrape/runner.py):

- `ROBOTSTXT_OBEY`: `True` (disabled only via `--ignore-robots` on single-spider runs)
- `USER_AGENT`: `os.environ.get("FACTCHECK_USER_AGENT", DEFAULT_USER_AGENT)`
- `DOWNLOAD_DELAY`: `1.0` (`RANDOMIZE_DOWNLOAD_DELAY = True`)
- `CONCURRENT_REQUESTS`: `8`, `CONCURRENT_REQUESTS_PER_DOMAIN`: `2`
- `AUTOTHROTTLE_ENABLED`: `True` (`START_DELAY = 1.0`, `MAX_DELAY = 10.0`, `TARGET_CONCURRENCY = 1.5`)
- `RETRY_TIMES`: `3` (`RETRY_HTTP_CODES = [500, 502, 503, 504]`)
- `HTTPERROR_ALLOWED_CODES`: `[403, 404]`
- `ITEM_PIPELINES`: `TextCleanupPipeline` (`200`), `FactCheckPipeline` (`300`)
- `DOWNLOADER_MIDDLEWARES`: `ScraplingFallbackMiddleware` (`750`)

---

## 2. Opt-In `scrapling` Settings

Defaults in `build_settings()` (`src/factcheck_scrape/runner.py:71-79`):
- `FACTCHECK_SCRAPLING_HEADLESS = True`
- `FACTCHECK_SCRAPLING_SOLVE_CLOUDFLARE = True`
- `FACTCHECK_SCRAPLING_TIMEOUT_MS = 60000`
- `FACTCHECK_SCRAPLING_WAIT_MS = 1000`
- `FACTCHECK_SCRAPLING_BLOCK_STATUSES = [403, 429, 503]`
- `FACTCHECK_SCRAPLING_REAL_CHROME = False`
- `FACTCHECK_SCRAPLING_BLOCK_WEBRTC = False`
- `FACTCHECK_SCRAPLING_HIDE_CANVAS = False`
- `FACTCHECK_SCRAPLING_ALLOW_WEBGL = True`

---

## 3. Config Files

- [`configs/expectations_v2.yaml`](../../configs/expectations_v2.yaml): `ExpectationSuite` thresholds (`min_body_full_rate: 0.95`, `min_verdict_l2_rate: 0.90`, `min_body_char_count: 300`), `required_not_null`, and per-agency `agency_overrides` (`agencia_lupa`, `e_farsas`).
- [`configs/schedule.yaml`](../../configs/schedule.yaml): Cron jobs in `America/Sao_Paulo` timezone (currently lists 8 of 10 active spiders, all `enabled: false`).
- [`src/factcheck_scrape/verdict_map_v1.json`](../../src/factcheck_scrape/verdict_map_v1.json): Declarative regex rules for `verdict_l2` (`version = "verdict_map_v1.0"`).

---

## 4. Data & Log Directory Layout

```text
data/
  raw/<agency_id>/<YYYY>/<MM>/<item_id>_<raw_sha256[:12]>.html.gz + .meta.json
  runs/<run_id>/items.jsonl + run.json
  state/seen_<agency_id>.db
  exports/<version>_<tier>/items.jsonl + manifest.json + datacard.md
logs/
  <run_id>.log
```
