# Schema Reference (`FactCheckItem` v2.0.0)

Single source of truth: [`src/factcheck_scrape/schema.py`](../../src/factcheck_scrape/schema.py) (`SCHEMA_VERSION = "2.0.0"`).
Machine-readable JSON Schema (Draft 2020-12): [`docs/schema.json`](../schema.json).

> **Rule:** Never edit `docs/schema.json` manually. Regenerate it with:
> ```bash
> .venv/bin/python -c "from factcheck_scrape.schema import write_json_schema; write_json_schema()"
> ```

---

## 1. Required Fields (10)

Every `FactCheckItem` must include non-empty values for:

| Field | Type | Notes |
|---|---|---|
| `item_id` | `string` | `sha256(f"{agency_id}\|{canonical_url}")` |
| `agency_id` | `string` | Agency identifier (e.g., `agencia_lupa`, `reuters`) |
| `agency_name` | `string` | Human-readable agency name |
| `spider` | `string` | Scrapy spider `name` |
| `source_url` | `string (uri)` | Discovered URL |
| `canonical_url` | `string (uri)` | Normalized URL without tracking params |
| `title` | `string` | Article title (must not equal item URL) |
| `published_at` | `string` | Publication timestamp (placeholders `-`, `–`, `—` rejected) |
| `collected_at` | `string` | UTC ISO-8601 collection timestamp |
| `run_id` | `string` | Execution identifier |

---

## 2. Optional & v2.0.0 Provenance Fields

### Core Content & Metadata
- `claim` (`string | null`), `summary` (`string | null`), `verdict` (`string | null`), `rating` (`string | null`), `author` (`string | null`), `body` (`string | null`), `language` (`string | null`), `country` (`string | null`), `topics` (`list[string]`), `tags` (`list[string]`), `entities` (`list[string]`), `source_type` (`string | null`).

### v2.0.0 Provenance, Full Text, Verdict & Multimodal Fields
| Field | Type | Default / Allowed Values |
|---|---|---|
| `schema_version` | `string` | `"2.0.0"` |
| `updated_at` | `string \| null` | `None` |
| `raw_sha256` | `string \| null` | SHA-256 hex digest of raw HTML bytes |
| `parser_version` | `string \| null` | `PARSER_VERSION` (`"2.0.0"`) |
| `git_commit` | `string \| null` | Short Git commit hash |
| `body_full` | `string \| null` | Full extracted article body |
| `body_source` | `enum \| null` | `jsonld_articleBody`, `html_container`, `summary_fallback`, `none`, `null` |
| `body_char_count` | `integer >= 0` | `0` |
| `claim_reviewed_raw` | `string \| null` | Raw claim text (never silently copied from `title`) |
| `claim_source` | `enum \| null` | `claimreview_jsonld`, `html_claim_box`, `title_explicit`, `missing`, `null` |
| `claim_is_title_duplicate` | `boolean` | `False` |
| `spider_claim_policy` | `string \| null` | e.g., `claimreview_or_none`, `title_strip_boato`, `no_distinct_claim`, `title_strip_verdict_prefix` |
| `rating_raw` | `string \| null` | Original agency rating/verdict label |
| `rating_scale_raw` | `string \| null` | e.g., `worst..best` from `reviewRating` |
| `verdict_l2` | `enum \| null` | `verdadeiro`, `enganoso_misto`, `falso`, `nei`, `null` |
| `verdict_source_status` | `enum \| null` | `claimreview_jsonld`, `html_badge`, `inferred_heuristic`, `missing`, `null` |
| `verdict_mapping_version` | `string \| null` | `"verdict_map_v1.0"` |
| `cited_urls` | `list[object]` | Extracted external URLs (see below) |
| `media_clues` | `list[string]` | Deterministic clues: `video`, `audio`, `image`, `chart`, `screenshot`, `cloned_site`, `text` |
| `agency_license_tier` | `string \| null` | e.g., `"restricted_2a"` |

### `cited_urls` Item Schema
Each entry in `cited_urls` (`src/factcheck_scrape/schema.py:104-119`) is an object with:
- `url` (`string`, required)
- `canonical_url` (`string`, required)
- `platform` (`string`, required: `youtube_video`, `youtube_short`, `instagram`, `tiktok`, `x_twitter`, `facebook`, `whatsapp`, `telegram`, `kwai`, `other`)
- `youtube_video_id` (`string | null`, 11-char ID if YouTube)
- `link_origin` (`string`, required: `claimreview_appearance`, `embed`, `body_link`)

---

## 3. Dual-Tier Export Matrix (`OPEN_TIER_FIELDS`)

`export_frame(..., tier="open")` (`src/factcheck_scrape/exporter.py:14-38,58-69`) **only** emits:
`schema_version`, `item_id`, `agency_id`, `agency_name`, `spider`, `source_url`, `canonical_url`, `published_at`, `updated_at`, `collected_at`, `raw_sha256`, `parser_version`, `git_commit`, `claim_source`, `claim_is_title_duplicate`, `spider_claim_policy`, `rating_raw`, `rating_scale_raw`, `verdict_l2`, `verdict_source_status`, `verdict_mapping_version`, `media_clues`, `agency_license_tier`, plus `youtube_video_ids` (sorted unique IDs extracted from `cited_urls`).

`body_full`, `body`, `summary`, `claim_reviewed_raw`, `author`, and raw HTML (`data/raw/`) are **excluded** from `tier=open`.
