# Documentation Index

Documentation for `mfnd-ptbr-factcheck-scrape` (`factcheck-scrape`) is organized using the [Diátaxis](https://diataxis.fr/) framework, complemented by C4 architecture diagrams, MADR Architectural Decision Records (ADRs), and compliance governance.

---

## Diátaxis Quadrants

| Quadrant | Document | Description |
|---|---|---|
| **Tutorial** *(learning-oriented)* | [tutorials/quickstart.md](tutorials/quickstart.md) | 5-minute end-to-end walkthrough: install, test, crawl 5 items, validate, re-parse, and export |
| **How-to Guides** *(task-oriented)* | [how-to/collect-and-backfill.md](how-to/collect-and-backfill.md) | Single/parallel collection, `incremental` vs. `backfill` modes, scheduling, and opt-in Scrapling |
| | [how-to/reparse-and-export.md](how-to/reparse-and-export.md) | Offline `reparse --from-raw`, `validate`/`quality`/`report`, and dual-tier `export-frame` |
| | [how-to/add-agency-spider.md](how-to/add-agency-spider.md) | Implementing a new `BaseFactCheckSpider` subclass with provenance and offline fixtures |
| **Reference** *(information-oriented)* | [reference/cli.md](reference/cli.md) | All 8 CLI subcommands, flags, defaults, exit codes, and known caveats |
| | [reference/schema.md](reference/schema.md) | `FactCheckItem` v2.0.0 contract, enums, `cited_urls`, `media_clues`, and `OPEN_TIER_FIELDS` |
| | [reference/spiders.md](reference/spiders.md) | Contracts for all 10 active `pt_BR` spiders and 3 disabled `pt_PT` spiders |
| | [reference/quality-expectations.md](reference/quality-expectations.md) | 9-check `ExpectationSuite`, thresholds, and `SpiderQuality` SLAs |
| | [reference/configuration.md](reference/configuration.md) | Scrapy settings, `FACTCHECK_USER_AGENT`, Scrapling options, `schedule.yaml`, and data layout |
| **Explanation** *(understanding-oriented)* | [explanation/architecture-and-provenance.md](explanation/architecture-and-provenance.md) | L0 purity, decoupled `RawArchive`, full-text extraction, provenance invariants, concurrency |
| | [explanation/verdict-taxonomy.md](explanation/verdict-taxonomy.md) | Separation of `rating_raw` and 4-level `verdict_l2`, rule ordering, and provenance priority |

---

## Architecture, Decisions & Governance

- **C4 Architecture:** [architecture/c4.md](architecture/c4.md) — Context, Container, and Component diagrams with ISO/IEC/IEEE 42010:2022 vocabulary.
- **Architectural Decision Records:** [adr/README.md](adr/README.md) — MADR records (`0001`–`0005`).
- **Compliance & Ethics:** [COMPLIANCE.md](COMPLIANCE.md) — Three-tier data governance, Brazilian Copyright Law, LGPD, CNS Resolution 510/2016, and takedown policy.
- **Machine-Readable Schema:** [schema.json](schema.json) — Auto-generated JSON Schema Draft 2020-12 (do not edit manually).

---

## Conventions & Roadmap

- **Docs-as-Code:** Documentation lives alongside source code and must be updated in the same PR as any behavioral change.
- **Language Policy:** All public repository documentation is written in English.
- **Roadmap:**
  - *Phase 1 (completed):* Repository-level docs, Diátaxis quadrants, C4 diagrams, MADR ADRs, and compliance alignment.
  - *Phase 2 (completed):* Topological in-code docstring overhaul (`What` / `Property` / `How-to-use` + contracts).
  - *Phase 3 (planned):* Automated CI documentation gates (link checker, schema freshness, co-change checks).
