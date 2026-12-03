# Spiders Reference

Technical contracts for all spiders in `src/factcheck_scrape/spiders/`, verified against source code (`v2.0.0`).

- **Active scope (`pt_BR`):** 10 spiders (`enabled = True`).
- **Disabled scope (`pt_PT`):** 3 spiders (`observador`, `poligrafo`, `publico`) with `enabled = False` since 2026-11-06. They are excluded from `factcheck-scrape list` and `run --spider all`.

---

## Active Spiders (`pt_BR`)

| `name` | `agency_id` | `allowed_domains` | `spider_claim_policy` | Discovery | `ClaimReview` | Scrapling |
|---|---|---|---|---|---|---|
| `afp_checamos` | `afp_checamos` | `checamos.afp.com` | `claimreview_or_none` | HTML + Drupal Views AJAX | Yes | No |
| `agencia_lupa` | `agencia_lupa` | `agencialupa.org`, `www.agencialupa.org` | `claimreview_or_none` | HTML `/checagem/` + `rel='next'` | Yes | No |
| `aos_fatos` | `aos_fatos` | `aosfatos.org`, `www.aosfatos.org` | `claimreview_or_none` | HTML `?formato=checagem` + `page=` | Yes | No |
| `boatos_org` | `boatos_org` | `boatos.org`, `www.boatos.org` | `title_strip_boato` | Annual XML sitemaps (2013–present) | No | No |
| `e_farsas` | `e_farsas` | `e-farsas.com`, `www.e-farsas.com` | `no_distinct_claim` | HTML listing + "Seguinte" pagination | Partial | No |
| `estadao_verifica` | `estadao_verifica` | `estadao.com.br` | `claimreview_or_none` | Arc XML sitemap index | Yes | No |
| `g1_fato_ou_fake` | `g1_fato_ou_fake` | `g1.globo.com` | `title_strip_verdict_prefix` | Globo XML sitemap index | No | No |
| `projeto_comprova` | `projeto_comprova` | `projetocomprova.com.br` | `claimreview_or_none` | HTML `?filter=verificacao` | Yes | No |
| `reuters_fact_check` | `reuters` | `reuters.com` | `claimreview_or_none` | HTML + PF JSON API | Yes | Opt-in (`real_chrome=True`) |
| `uol_confere` | `uol_confere` | `uol.com.br`, `noticias.uol.com.br` | `claimreview_or_none` | HTML + Service JSON + Sitemap fallback | Yes | No |

---

## `body_selectors` by Active Spider

- `afp_checamos`: `(".article-entry", ".entry-content", "article")`
- `agencia_lupa`: `(".post-content", ".entry-content", "article")`
- `aos_fatos`: `(".entry-content", "article")`
- `boatos_org`: `(".entry-content", "article")`
- `e_farsas`: `("#mvp-content-main", ".mvp-content-main", "article")`
- `estadao_verifica`: `(".n--noticia__content", "[itemprop='articleBody']", "article")`
- `g1_fato_ou_fake`: `(".mc-article-body", ".content-text__container", "article")`
- `projeto_comprova`: `(".answer__content", ".entry-content", "article")`
- `reuters_fact_check`: `("[data-testid='Body']", ".article-body__content", "article")`
- `uol_confere`: `(".c-news__body", ".text", ".news-body", "article")`

---

## Known Fragilities (Active Spiders)

- `afp_checamos`: Hardcoded Drupal `view_name=rubriques` and `view_display_id=page_2` in AJAX pagination.
- `agencia_lupa`: WordPress CSS selectors (`div.archive-body article a.feed-link`); badge labels in `LUPA_BADGE_LABELS`.
- `aos_fatos`: `published_at` relies primarily on JSON-LD.
- `boatos_org`: No `ClaimReview` JSON-LD; high historical volume (2013–present).
- `e_farsas`: MVP WordPress theme selectors; pagination depends on `"Seguinte"` text.
- `g1_fato_ou_fake`: Globo CMS microdata selectors and `VERDICT_PATTERN` regex.
- `projeto_comprova`: Specific `a.answer__title__link` selector.
- `reuters_fact_check`: Aggressive Cloudflare protection; requires opt-in `scrapling` (`real_chrome=True`, `block_webrtc=True`, `hide_canvas=True`) and `DOWNLOAD_DELAY=2.0`.
- `uol_confere`: High complexity (3-level fallback: HTML → Service JSON → Sitemaps); custom browser headers to avoid `403`.

---

## Disabled Spiders (`pt_PT`, Historical Reference)

All three have `enabled = False`:
- `observador` (`ObservadorSpider`, PT)
- `poligrafo` (`PoligrafoSpider`, PT)
- `publico` (`PublicoSpider`, PT)
