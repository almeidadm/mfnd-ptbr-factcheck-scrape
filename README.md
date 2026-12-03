# mfnd-ptbr-factcheck-scrape

[![CI](https://img.shields.io/badge/CI-ruff%20%2B%20pytest%20%2B%20schema-brightgreen)](.github/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Schema v2.0.0](https://img.shields.io/badge/schema-v2.0.0-informational)](docs/schema.json)

**Layer L0** (collection, raw HTML archiving, deterministic parsing, data quality gating, and reproducible dual-tier export) of the **MFND-PTBR** ecosystem for multimodal fake news detection in Brazilian Portuguese (`pt_BR`).

Package and CLI name: `factcheck-scrape`.

---

## What & Why (Scope Boundaries)

`mfnd-ptbr-factcheck-scrape` is designed as a **pure L0 ingestion layer** over **10 active Brazilian fact-checking agencies**. It is strictly topic-agnostic and LLM-free so that upstream data collection remains deterministic, auditable, and decoupled from downstream modeling.

| In Scope (L0) | Out of Scope (Downstream Layers) |
|---|---|
| HTTP discovery & crawling across 10 `pt_BR` agencies | LLM calls, prompts, or zero/few-shot classification |
| Append-only raw HTML + JSON-LD archiving (`RawArchive`) | Thematic filtering (e.g., economy-only subsets) |
| Deterministic parsing to `FactCheckItem` (`schema_version = "2.0.0"`) | Search query generation or YouTube Data API collection |
| Declarative 4-level `verdict_l2` mapping (`verdict_map_v1.json`) | Human annotation workflows |
| Deterministic extraction of `cited_urls` (incl. `youtube_video_id`) and `media_clues` | Model training or multimodal fusion |
| 9-check `ExpectationSuite` quality gate & dual-tier `export-frame` | Redistributing full article bodies or raw HTML publicly |

---

## Architecture at a Glance

```mermaid
flowchart LR
  A["Fetcher<br/>(Scrapy + opt-in Scrapling)"] --> B["RawArchive<br/>(.html.gz + .meta.json)"]
  B --> C["DeterministicParser<br/>(FactCheckItem v2.0.0)"]
  C --> D["TextCleanup & FactCheck<br/>Pipelines (Dedupe + JSONL)"]
  D --> E["Quality Gate<br/>(ExpectationSuite + SLAs)"]
  E --> F["SnapshotExporter<br/>(tier=open | tier=internal)"]
```

For full C4 context, container, and component diagrams, see [docs/architecture/c4.md](docs/architecture/c4.md).

---

## Supported Agencies (`pt_BR`)

| `spider` (`name`) | `agency_id` | Agency | Discovery | `ClaimReview` | `spider_claim_policy` |
|---|---|---|---|---|---|
| `afp_checamos` | `afp_checamos` | AFP Checamos | HTML listing + Drupal AJAX | Yes | `claimreview_or_none` |
| `agencia_lupa` | `agencia_lupa` | Agência Lupa | HTML `/checagem/` listing | Yes | `claimreview_or_none` |
| `aos_fatos` | `aos_fatos` | Aos Fatos | HTML `?formato=checagem` | Yes | `claimreview_or_none` |
| `boatos_org` | `boatos_org` | Boatos.org | Annual XML sitemaps | No | `title_strip_boato` |
| `e_farsas` | `e_farsas` | E-farsas | HTML listing | Partial | `no_distinct_claim` |
| `estadao_verifica` | `estadao_verifica` | Estadão Verifica | Arc XML sitemap index | Yes | `claimreview_or_none` |
| `g1_fato_ou_fake` | `g1_fato_ou_fake` | G1 Fato ou Fake | Globo XML sitemap index | No | `title_strip_verdict_prefix` |
| `projeto_comprova` | `projeto_comprova` | Projeto Comprova | HTML listing | Yes | `claimreview_or_none` |
| `reuters_fact_check` | `reuters` | Reuters Fact Check (pt-BR) | HTML + PF API (`scrapling` opt-in) | Yes | `claimreview_or_none` |
| `uol_confere` | `uol_confere` | UOL Confere | HTML + Service JSON + Sitemap | Yes | `claimreview_or_none` |

> **Note:** Three Portuguese (`pt_PT`) spiders (`observador`, `poligrafo`, `publico`) are retained in the codebase for historical reference but are declaratively disabled (`enabled = False`). They are excluded from `factcheck-scrape list` and `run --spider all`. See [docs/reference/spiders.md](docs/reference/spiders.md) and [ADR-0001](docs/adr/0001-ptbr-ten-agencies-scope.md).

---

## Installation & Quickstart

Requires **Python 3.12+** and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/almeidadm/mfnd-ptbr-factcheck-scrape.git
cd mfnd-ptbr-factcheck-scrape

uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
```

Optional extras:

```bash
uv pip install -e ".[analysis]"   # pandas, numpy, spacy, jupyterlab
uv pip install -e ".[scrapling]"  # opt-in stealth browser fallback (e.g., reuters_fact_check)
```

Run your first controlled collection and validation:

```bash
# 1. List active pt_BR spiders
factcheck-scrape list

# 2. Collect up to 20 items from a single agency
factcheck-scrape run --spider agencia_lupa --max-items 20

# 3. Validate the latest run against the 9-expectation quality gate
factcheck-scrape validate --strict

# 4. Re-parse archived raw HTML offline (no network requests)
factcheck-scrape reparse --from-raw --agency agencia_lupa

# 5. Export a public tier=open snapshot with SHA-256 manifest and Data Card
factcheck-scrape export-frame --tier open --version frame_v2_20261202
```

---

## Documentation Map

Documentation is organized following the [Diátaxis](https://diataxis.fr/) framework in [docs/README.md](docs/README.md):

| Section | Purpose | Entry Point |
|---|---|---|
| **Tutorials** | Learning-oriented end-to-end walkthrough | [docs/tutorials/quickstart.md](docs/tutorials/quickstart.md) |
| **How-to Guides** | Task-oriented operational recipes | [docs/how-to/collect-and-backfill.md](docs/how-to/collect-and-backfill.md) |
| **Reference** | Exact CLI, schema, spiders, quality, config specs | [docs/reference/cli.md](docs/reference/cli.md) |
| **Explanation** | Design rationale, provenance, verdict taxonomy | [docs/explanation/architecture-and-provenance.md](docs/explanation/architecture-and-provenance.md) |
| **Architecture** | C4 Context, Container, and Component diagrams | [docs/architecture/c4.md](docs/architecture/c4.md) |
| **Decisions (ADRs)** | MADR Architectural Decision Records | [docs/adr/README.md](docs/adr/README.md) |
| **Governance** | Ethics, LGPD, copyright, and three-tier data access | [docs/COMPLIANCE.md](docs/COMPLIANCE.md) |

---

## Governance & Licensing

- **Code:** Open-source under the [MIT License](LICENSE).
- **Data:** Governed by a strict three-tier access model documented in [docs/COMPLIANCE.md](docs/COMPLIANCE.md). Public `tier=open` exports exclude `body_full`, `body`, `summary`, `claim_reviewed_raw`, `author`, and raw HTML (`data/raw/`).
- **Collection defaults & responsibility:** `ROBOTSTXT_OBEY = True` by default, conservative rate limiting (`DOWNLOAD_DELAY`, `AutoThrottle`), and opt-in `scrapling`. Because publisher terms vary by site and change over time, this repository provides no legal warranty regarding third-party Terms of Use; users remain responsible for reviewing applicable terms and laws in their jurisdiction.

---

## Contributing & Citation

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, fixture requirements, and PR gates, and [CHANGELOG.md](CHANGELOG.md) for release history.

Machine-readable citation metadata is available in [CITATION.cff](CITATION.cff):

```bibtex
@software{miranda2026factcheckscrape,
  author  = {Miranda, Diego de Almeida},
  title   = {mfnd-ptbr-factcheck-scrape: L0 Fact-Checking Collection and Validation Pipeline for MFND-PTBR},
  year    = {2026},
  version = {2.0.0},
  url     = {https://github.com/almeidadm/mfnd-ptbr-factcheck-scrape},
  license = {MIT}
}
```
