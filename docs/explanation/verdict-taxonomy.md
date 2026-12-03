# Verdict Taxonomy (`rating_raw` vs. `verdict_l2`)

---

## 1. Separating Raw Ratings from Standardized Labels

Fact-checking agencies use heterogeneous rating vocabularies (e.g., *Falso*, *Enganoso*, *Exagerado*, *Insustentável*, *Verdade, mas*). Mixing raw strings with heuristic guesses obscures provenance.

In v2.0.0, `extract_verdict_with_provenance()` (`src/factcheck_scrape/spiders/base.py:193-227`) separates:
- `rating_raw`: the original agency label (or `None`).
- `verdict_l2`: standardized 4-level label (`verdadeiro`, `enganoso_misto`, `falso`, `nei`).
- `verdict_source_status`: `claimreview_jsonld` > `html_badge` > `inferred_heuristic` > `missing`.

---

## 2. Normalization & Rule Ordering (`verdict_map_v1.json`)

`map_rating_to_verdict_l2()` (`src/factcheck_scrape/verdict_map.py:42-52`) normalizes text by:
1. Lowercasing and stripping Unicode combining accents (`NFKD`).
2. Replacing non-word/non-comma punctuation with spaces and collapsing whitespace.

Rules in `src/factcheck_scrape/verdict_map_v1.json` are evaluated **top-to-bottom**, returning on first match:
1. Negation phrases (`nao e verdade`, `e falso que`, `nao procede`, etc.) → `falso` (evaluated *before* `verdadeiro` so `"não é verdade"` is never misclassified as `verdadeiro`).
2. Mixed/misleading labels (`verdade, mas`, `parcialmente`, `fora de contexto`, `enganoso`, `exagerado`, `impreciso`, `distorcido`, `subestimado`) → `enganoso_misto`.
3. Insufficient evidence (`insustentavel`, `sem comprovacao`, `nao ha evidencias`, `inconclusivo`, `nei`) → `nei`.
4. Explicit false labels (`falso`, `fake`, `boato`, `hoax`, `montagem`, `errado`, `incorreto`, `golpe`) → `falso`.
5. Explicit true labels (`verdadeiro`, `e verdade`, `tem razao`, `fato`, `correto`, `comprovado`, `procede`, `true`) → `verdadeiro`.
