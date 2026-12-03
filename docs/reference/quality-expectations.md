# Quality Expectations & SLAs Reference

Sources: [`src/factcheck_scrape/expectations.py`](../../src/factcheck_scrape/expectations.py), [`src/factcheck_scrape/quality.py`](../../src/factcheck_scrape/quality.py), and [`configs/expectations_v2.yaml`](../../configs/expectations_v2.yaml).

---

## 1. `ExpectationSuite` (9 Checks)

Executed by `factcheck-scrape validate [--strict]`:

| # | Expectation Name | Severity | Rule |
|---|---|---|---|
| 1 | `expect_schema_valid` | `error` | Validates every item with `validate_item()` (JSON Schema Draft 2020-12 + quality checks) |
| 2 | `expect_required_fields_not_null` | `error` | Checks `required_not_null` fields are not `None` or `""` |
| 3 | `expect_valid_formats` | `error` | ISO-8601 `published_at`, HTTP(S) `canonical_url` without `utm_*`/tracking params, 64-hex `raw_sha256` |
| 4 | `expect_values_in_allowed_sets` | `error` | Checks `FIELD_ENUMS` (`body_source`, `claim_source`, `verdict_l2`, `verdict_source_status`) |
| 5 | `expect_unique_identifiers` | `error` | No duplicate `item_id` or `canonical_url` within the run |
| 6 | `expect_no_html_or_mojibake` | `error` | No residual HTML tags, `&nbsp;`, or mojibake markers in `title`, `summary`, `body_full` |
| 7 | `expect_cross_field_consistency` | `error` | `(body_full is None) == (body_source == "none")`, `body_char_count == len(body_full or "")`, `claim_reviewed_raw` vs `claim_source`, `verdict_l2` vs `verdict_source_status` |
| 8 | `expect_body_completeness` | `error` | Fraction of items with `body_char_count >= min_body_char_count` (`300`) must be `>= min_body_full_rate` (`0.95`) |
| 9 | `expect_verdict_completeness` | `error` | Fraction of items with non-empty `verdict_l2` must be `>= min_verdict_l2_rate` (`0.90`) |

> **Known Config Discrepancy:** `configs/expectations_v2.yaml` defines `agency_overrides` for `agencia_lupa` and `e_farsas` (`min_verdict_l2_rate: 0.80`), but `ExpectationSuite.__init__` (`src/factcheck_scrape/expectations.py:99-123`) does not currently read `agency_overrides`.

---

## 2. `SpiderQuality` & SLAs (`quality --strict`)

`analyze_items()` (`src/factcheck_scrape/quality.py:117-166`) computes per-spider metrics:
- `body_full_rate`: items with `len(body_full or body) >= 300` / `total_items`
- `verdict_l2_fill_rate`: items with non-empty `verdict_l2` / `total_items`
- `claim_title_dup_rate`: items with `claim_is_title_duplicate == True` / `total_items`
- `cited_urls_rate`: items with non-empty `cited_urls` / `total_items`
- `youtube_links_count`: count of `cited_urls` entries with `youtube_video_id`

`evaluate_slas()` (`src/factcheck_scrape/quality.py:169-190`) flags any spider where `body_full_rate < 0.95` or `verdict_l2_fill_rate < 0.90`.
