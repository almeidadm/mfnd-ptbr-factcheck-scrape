# AGENTS.md

Operational instructions and engineering contracts for AI agents and human contributors working in `mfnd-ptbr-factcheck-scrape` (package/CLI: `factcheck-scrape`).

---

## 1. Role in the MFND-PTBR Ecosystem

`mfnd-ptbr-factcheck-scrape` is the **pure Layer L0** (topic-agnostic and **LLM-free**) of the **MFND-PTBR** ecosystem. It collects, archives (`RawArchive`), and deterministically parses fact-checks from **10 active Brazilian agencies in `pt_BR`**.

- **Prohibited in this repository:** LLM calls or prompts, thematic economy filters, YouTube Data API search/collection logic, or manual edits to `docs/schema.json`.
- **Disabled `pt_PT` spiders:** `observador`, `poligrafo`, and `publico` remain in `src/factcheck_scrape/spiders/` with `enabled = False` for historical reference and are excluded from `list_spiders()` and `run --spider all`.

---

## 2. Main Commands

```bash
# Setup
uv venv && source .venv/bin/activate && uv pip install -e ".[dev]"

# Collection and offline re-parsing
factcheck-scrape list
factcheck-scrape run --spider afp_checamos [--max-items 20]
factcheck-scrape run --spider all [--mode incremental|backfill] [--max-parallel 4]
factcheck-scrape reparse --from-raw [--agency agencia_lupa] [--run-id <id>]

# Quality gate, SLAs, and run reports
factcheck-scrape validate [--run-id <id>] [--strict] [--json] [--report-out <path>]
factcheck-scrape quality [--run-id <id>] [--strict] [--json]
factcheck-scrape report [--count 1] [--json]

# Dual-tier export (tier=open vs. tier=internal)
factcheck-scrape export-frame --tier open --version frame_v2_YYYYMMDD

# Tests and lint
.venv/bin/ruff check src/ tests/
.venv/bin/pytest tests/ -m "not smoke" -q
```

---

## 3. Architecture Invariants (v2.0.0)

1. **Single Schema Source (`src/factcheck_scrape/schema.py`):** `FactCheckItem` (`schema_version = "2.0.0"`) generates `docs/schema.json` (JSON Schema Draft 2020-12). Never edit `docs/schema.json` manually; regenerate it via `write_json_schema()`.
2. **Explicit Provenance in All Spiders (`src/factcheck_scrape/spiders/base.py`):**
   - `extract_body_with_source(...)` uses `xpath("string(.)")` ignoring `nav`/`aside`/`footer`/`script`/`style`.
   - `extract_claim_with_source(...)` **never** silently copies `title` into `claim_reviewed_raw`.
   - `extract_verdict_with_provenance(...)` preserves `rating_raw` and maps `verdict_l2` to 4 levels (`verdadeiro`, `enganoso_misto`, `falso`, `nei`) via `verdict_map_v1.json`.
   - Pass `response=response` and `jsonld_items=jsonld_items` to `build_item(...)`.
3. **Quality Gate (`src/factcheck_scrape/expectations.py` + `configs/expectations_v2.yaml`):** 9 deterministic expectations (schema, required not-null, formats, allowed enums, unique identifiers, no HTML/mojibake, cross-field consistency, body completeness, verdict completeness).
4. **Scientific & Legal Compliance (`docs/COMPLIANCE.md`):**
   - `ROBOTSTXT_OBEY = True` by default.
   - Avoid blanket legal or Terms-of-Service warranties in documentation; state concretely what the tool enforces (`ROBOTSTXT_OBEY = True`, rate limiting, opt-in `scrapling`, and `tier=open` exclusions of `body_full`, `body`, `summary`, `claim_reviewed_raw`, `author`, and raw HTML).
   - `scrapling` is strictly opt-in (`pip install -e ".[scrapling]"`).

---

## 4. Coding, Technical-Debt & Documentation Gates

- `from __future__ import annotations` in all Python files; Ruff (`line-length = 100`, `E/F/I`, Python 3.12).
- Do not duplicate logic across spiders: extract shared helpers into `spiders/base.py` or `spiders/helpers/`.
- **Documentation Co-Change Gate:** Any PR that modifies CLI flags, schema fields, quality expectations, spider contracts, or configuration defaults **must** update the corresponding docs in `docs/`, `README.md`, and `AGENTS.md` in the same PR.
- Manual technical-debt gates: `radon cc -j -n C src/`, `vulture src/ --min-confidence 80`, `pylint --enable=duplicate-code src/`, `diff-cover`.
