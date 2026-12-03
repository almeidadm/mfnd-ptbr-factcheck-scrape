# Contributing to `mfnd-ptbr-factcheck-scrape`

Thank you for contributing to `mfnd-ptbr-factcheck-scrape`. This guide addresses the main onboarding steps, architectural boundaries, and quality gates for the repository.

---

## 1. Scope Boundaries (Layer L0)

Before proposing a feature or opening a pull request, verify that your change belongs in **Layer L0**:

- **In scope:** spider discovery/parsing for `pt_BR` fact-checking agencies, `RawArchive` storage, deterministic schema v2.0.0 normalization, `verdict_map_v1.json` rules, `cited_urls`/`media_clues` extraction, `ExpectationSuite` checks, and `export-frame`.
- **Out of scope:** LLM calls or prompts, thematic filtering (e.g., economy-only classifiers), YouTube Data API queries, or human annotation interfaces.

---

## 2. Development Environment Setup

Requires **Python >= 3.12** and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/almeidadm/mfnd-ptbr-factcheck-scrape.git
cd mfnd-ptbr-factcheck-scrape

uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
```

Optional extras:

- `uv pip install -e ".[analysis]"` — installs `pandas`, `numpy`, `matplotlib`, `seaborn`, `spacy`, `jupyterlab`.
- `uv pip install -e ".[scrapling]"` — installs `scrapling[fetchers]` for opt-in stealth browser fallback.

Verify your local setup:

```bash
.venv/bin/ruff check src/ tests/
.venv/bin/pytest tests/ -m "not smoke" -q
```

---

## 3. Codebase Navigation

| Path | Responsibility |
|---|---|
| `src/factcheck_scrape/cli.py` | CLI entrypoint (`factcheck-scrape`) and subcommands |
| `src/factcheck_scrape/schema.py` | `FactCheckItem` dataclass, JSON Schema generation, item validation |
| `src/factcheck_scrape/raw_archive.py` | Append-only `.html.gz` + `.meta.json` archive |
| `src/factcheck_scrape/reparser.py` | Offline re-parsing from `RawArchive` |
| `src/factcheck_scrape/expectations.py` | Declarative 9-check `ExpectationSuite` |
| `src/factcheck_scrape/exporter.py` | Dual-tier `export-frame` (`open` / `internal`) + `manifest.json` + `datacard.md` |
| `src/factcheck_scrape/spiders/` | `BaseFactCheckSpider`, agency spiders, and `helpers/` |
| `configs/` | `expectations_v2.yaml` and `schedule.yaml` |
| `tests/fixtures/spiders/` | Frozen HTML/JSON fixtures for offline spider tests |
| `docs/` | Diátaxis documentation, C4 architecture, ADRs, compliance, and `schema.json` |

---

## 4. Pull Request Workflow & Co-Change Gate

1. **Commit messages:** Follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).
2. **Documentation Co-Change Gate:** Any PR that modifies CLI flags, schema fields, quality expectations, spider contracts, or configuration defaults **must** include the corresponding documentation updates in `docs/`, `README.md`, or `AGENTS.md` in the same PR.
3. **Never edit `docs/schema.json` manually:** It is generated from `src/factcheck_scrape/schema.py`. Regenerate it with:
   ```bash
   .venv/bin/python -c "from factcheck_scrape.schema import write_json_schema; write_json_schema()"
   ```
4. **Architectural changes:** Significant design changes should be accompanied by an ADR in [docs/adr/](docs/adr/README.md) using the MADR format.

---

## 5. Code Quality & Testing Requirements

- Include `from __future__ import annotations` in all Python modules.
- Line length is `100` characters; Ruff lint rules `E`, `F`, `I` targeting Python 3.12 (`pyproject.toml`).
- **Offline fixtures required:** Any PR adding or modifying a spider must include frozen HTML/JSON fixtures under `tests/fixtures/spiders/<spider_name>/` and offline unit tests. Do not rely on live network requests in CI.
- **CI checks** (`.github/workflows/ci.yml`):
  - `ruff check src/ tests/ scripts/`
  - `pytest tests/ -m "not smoke" -q`
  - `Draft202012Validator.check_schema(generate_json_schema())`
  - `python scripts/check_docs.py links` (relative Markdown links and heading anchors)
  - `python scripts/check_docs.py schema` (`docs/schema.json` freshness)
  - `pytest --doctest-modules src/ -q`
  - `python scripts/check_docs.py docstrings` (100% AST public docstring coverage)
  - `python scripts/check_docs.py citation` (`CITATION.cff` CFF 1.2.0 validation)
  - `python scripts/check_docs.py co-change` (PR docs co-change gate; bypass with label `skip-docs-check` for internal-only refactors)
- **Manual technical-debt checks** recommended before large refactors:
  - `radon cc -j -n C src/`
  - `vulture src/ --min-confidence 80`
  - `pylint --enable=duplicate-code src/`

---

## 6. Reporting Issues & Compliance

- **Layout breakages / anti-bot changes:** Open a GitHub Issue with the spider `name`, failing URL, HTTP status, and (if available) weekly smoke test output.
- **Takedown or attribution requests:** Follow the process in [docs/COMPLIANCE.md](docs/COMPLIANCE.md#4-takedown-and-contact-policy).
- **Governance:** Avoid blanket legal or Terms-of-Service warranties in documentation; state concretely what the tool enforces (`ROBOTSTXT_OBEY = True`, rate limiting, opt-in `scrapling`, and `tier=open` exclusions). Never expose `tier=internal` fields (`body_full`, `summary`, `claim_reviewed_raw`, `author`, raw HTML) in `OPEN_TIER_FIELDS`.
