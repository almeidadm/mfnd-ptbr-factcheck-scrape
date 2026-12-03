# Tutorial: Quickstart (End-to-End)

This tutorial walks you through installing `factcheck-scrape`, verifying the offline test suite, running a 5-item controlled crawl, validating data quality, re-parsing from raw HTML, and exporting a `tier=open` snapshot.

**Time required:** ~5 minutes.

---

## 1. Prerequisites

- **Python 3.12+**
- [`uv`](https://docs.astral.sh/uv/) package manager

---

## 2. Clone and Install

```bash
git clone https://github.com/almeidadm/mfnd-ptbr-factcheck-scrape.git
cd mfnd-ptbr-factcheck-scrape

uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
```

Verify the installation by running the offline test suite and linter:

```bash
.venv/bin/ruff check src/ tests/
.venv/bin/pytest tests/ -m "not smoke" -q
```

---

## 3. List Active Spiders

```bash
factcheck-scrape list
```

You should see the 10 active `pt_BR` spiders:

```text
afp_checamos
agencia_lupa
aos_fatos
boatos_org
e_farsas
estadao_verifica
g1_fato_ou_fake
projeto_comprova
reuters_fact_check
uol_confere
```

---

## 4. Run a Controlled 5-Item Crawl

Use a temporary `--data-dir` so your workspace stays clean:

```bash
factcheck-scrape run \
  --spider agencia_lupa \
  --max-items 5 \
  --data-dir /tmp/fc-tutorial \
  --run-id tutorial-run-01
```

Inspect the generated artifacts:

- `/tmp/fc-tutorial/runs/tutorial-run-01/items.jsonl` — normalized `FactCheckItem` v2.0.0 records
- `/tmp/fc-tutorial/runs/tutorial-run-01/run.json` — run metadata, counts, and `items_sha256`
- `/tmp/fc-tutorial/raw/agencia_lupa/` — append-only `.html.gz` + `.meta.json` snapshots
- `/tmp/fc-tutorial/state/seen_agencia_lupa.db` — SQLite deduplication state

---

## 5. Validate Data Quality

Run the 9-check `ExpectationSuite` against the run:

```bash
factcheck-scrape validate \
  --data-dir /tmp/fc-tutorial \
  --run-id tutorial-run-01 \
  --strict
```

And inspect per-spider quality metrics:

```bash
factcheck-scrape quality \
  --data-dir /tmp/fc-tutorial \
  --run-id tutorial-run-01
```

---

## 6. Re-Parse Offline from `RawArchive`

Re-parse the archived HTML snapshots without making any network requests:

```bash
factcheck-scrape reparse \
  --from-raw \
  --agency agencia_lupa \
  --data-dir /tmp/fc-tutorial \
  --run-id tutorial-reparse-01
```

---

## 7. Export a `tier=open` Snapshot

Export an immutable public snapshot (`tier=open` excludes `body_full`, `body`, `summary`, `claim_reviewed_raw`, `author`, and raw HTML):

```bash
factcheck-scrape export-frame \
  --tier open \
  --version tutorial_v2 \
  --data-dir /tmp/fc-tutorial
```

Verify the generated files in `/tmp/fc-tutorial/exports/tutorial_v2_open/`:

- `items.jsonl`
- `datacard.md`
- `manifest.json` (contains SHA-256 checksums for `items.jsonl` and `datacard.md`)

---

## Next Steps

- Operational collection & backfill: [../how-to/collect-and-backfill.md](../how-to/collect-and-backfill.md)
- Full CLI reference: [../reference/cli.md](../reference/cli.md)
- Schema v2.0.0 specification: [../reference/schema.md](../reference/schema.md)
