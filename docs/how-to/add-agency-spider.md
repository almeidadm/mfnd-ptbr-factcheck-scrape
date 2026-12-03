# How-To: Add a New Agency Spider

This guide describes how to add a new `pt_BR` fact-checking agency spider while preserving `FactCheckItem` v2.0.0 provenance invariants.

---

## 1. Subclass `BaseFactCheckSpider`

Create `src/factcheck_scrape/spiders/<agency_id>.py` inheriting from `BaseFactCheckSpider` (`src/factcheck_scrape/spiders/base.py`):

```python
from __future__ import annotations

from .base import BaseFactCheckSpider


class ExampleAgencySpider(BaseFactCheckSpider):
    name = "example_agency"
    agency_id = "example_agency"
    agency_name = "Example Agency"
    allowed_domains = ["example.org"]
    spider_claim_policy = "claimreview_or_none"
    body_selectors = (".article-content", "article")
    agency_license_tier = "restricted_2a"
    enabled = True
    start_urls = ["https://example.org/fact-checks/"]
```

---

## 2. Implement `parse` and `parse_article`

Follow the v2.0.0 provenance rules:

1. Extract JSON-LD with `jsonld_items = self.extract_jsonld(response)`.
2. Extract `body_full` and `body_source` via `self.extract_body_with_source(response, *jsonld_items)`.
3. Extract `claim_reviewed_raw` and `claim_source` via `self.extract_claim_with_source(claim_review, article, ...)` — **never** silently copy `title` into `claim_reviewed_raw`.
4. Extract verdict provenance via `self.extract_verdict_with_provenance(claim_review, badge_text=..., heuristic_sources=...)`.
5. Validate required fields (`title`, `published_at`) with `self.validate_extracted_article(...)`.
6. Pass `response=response` and `jsonld_items=jsonld_items` to `self.build_item(...)` so `RawArchive`, `raw_sha256`, `cited_urls`, and `media_clues` are populated automatically.

---

## 3. Register the Spider

Add your spider class to `SPIDER_CLASSES` and `__all__` in `src/factcheck_scrape/spiders/__init__.py`.

---

## 4. Add Offline Fixtures and Tests

1. Save representative HTML (and JSON/sitemap if applicable) fixtures under `tests/fixtures/spiders/<spider_name>/`.
2. Add offline unit tests in `tests/test_spiders.py` (or a dedicated test file) verifying:
   - `parse_article` output passes `validate_item()`.
   - `body_full`, `claim_source`, `verdict_l2`, and `verdict_source_status` behave as expected.
   - `reparse --from-raw` works deterministically.
3. Run the test suite and linter:
   ```bash
   .venv/bin/ruff check src/ tests/
   .venv/bin/pytest tests/ -m "not smoke" -q
   ```

---

## 5. Update Documentation (Co-Change Gate)

In the same PR, update:
- [docs/reference/spiders.md](../reference/spiders.md) with the new spider contract.
- [docs/COMPLIANCE.md](../COMPLIANCE.md) with the agency's `robots.txt`, `ClaimReview`, copyright, and anti-bot assessment.
- [README.md](../../README.md) supported agencies table.
