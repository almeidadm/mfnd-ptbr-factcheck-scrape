from __future__ import annotations

from factcheck_scrape.expectations import ExpectationSuite, validate_items
from factcheck_scrape.spiders.afp_checamos import AfpChecamosSpider
from factcheck_scrape.spiders.agencia_lupa import AgenciaLupaSpider
from factcheck_scrape.spiders.aosfatos import AosFatosSpider
from factcheck_scrape.spiders.boatos_org import BoatosOrgSpider
from factcheck_scrape.spiders.e_farsas import EFarsasSpider
from factcheck_scrape.spiders.estadao_verifica import EstadaoVerificaSpider
from factcheck_scrape.spiders.g1_fato_ou_fake import G1FatoOuFakeSpider
from factcheck_scrape.spiders.projeto_comprova import ProjetoComprovaSpider
from factcheck_scrape.spiders.reuters_fact_check import ReutersFactCheckSpider
from factcheck_scrape.spiders.uol_confere import UolConfereSpider
from factcheck_scrape.text_cleanup import TextCleanupPipeline
from tests.helpers import load_fixture, make_html_response


def _valid_item(idx: int = 1) -> dict:
    body = "Corpo completo da checagem economica com detalhes verificaveis. " * 8
    return {
        "schema_version": "2.0.0",
        "item_id": f"item-{idx}",
        "agency_id": "agencia_lupa",
        "agency_name": "Agencia Lupa",
        "spider": "agencia_lupa",
        "source_url": f"https://www.agencialupa.org/checagem/{idx}/",
        "canonical_url": f"https://www.agencialupa.org/checagem/{idx}",
        "title": f"Titulo {idx}",
        "published_at": "2026-12-01T10:00:00+00:00",
        "collected_at": "2026-12-02T10:00:00+00:00",
        "run_id": "run-1",
        "raw_sha256": "a" * 64,
        "parser_version": "2.0.0",
        "body_full": body,
        "body_source": "html_container",
        "body_char_count": len(body),
        "claim_reviewed_raw": "Claim checada",
        "claim_source": "claimreview_jsonld",
        "claim_is_title_duplicate": False,
        "verdict_l2": "falso",
        "verdict_source_status": "claimreview_jsonld",
    }


def test_expectation_suite_passes_on_valid_items() -> None:
    report = validate_items([_valid_item(1), _valid_item(2)])
    assert report.success is True
    assert report.failed_count == 0
    assert report.passed_count == 9


def test_expectation_suite_catches_duplicates_html_and_inconsistency() -> None:
    bad1 = _valid_item(1)
    bad1["body_full"] = "<p>Texto com tag</p>"
    bad1["body_char_count"] = 5
    bad2 = _valid_item(1)  # duplicate item_id & canonical_url
    bad2["verdict_l2"] = None
    bad2["verdict_source_status"] = "missing"

    report = ExpectationSuite().evaluate([bad1, bad2])
    assert report.success is False
    failed = {r.name for r in report.results if not r.success}
    assert "expect_unique_identifiers" in failed
    assert "expect_no_html_or_mojibake" in failed
    assert "expect_cross_field_consistency" in failed
    assert "expect_body_completeness" in failed
    assert "expect_verdict_completeness" in failed


def test_expectation_suite_on_all_10_active_spider_fixtures() -> None:
    cases = [
        (AfpChecamosSpider, "afp_checamos", "https://checamos.afp.com/doc.afp.com.1"),
        (AgenciaLupaSpider, "agencia_lupa", "https://www.agencialupa.org/checagem/2026/01/06/maduro-drogas-e-petroleo-o-que-e-fato-no-discurso-de-trump/"),
        (AosFatosSpider, "aos_fatos", "https://www.aosfatos.org/noticias/nao-verdade-foto-mostra-missil-iraniano-mensagem-vitimas-epstein/"),
        (BoatosOrgSpider, "boatos_org", "https://www.boatos.org/saude/perigo-hoax-mamografia-causar-cancer-tireoide.html"),
        (EFarsasSpider, "e_farsas", "https://www.e-farsas.com/exemplo.html"),
        (EstadaoVerificaSpider, "estadao_verifica", "https://www.estadao.com.br/estadao-verifica/exemplo/"),
        (G1FatoOuFakeSpider, "g1_fato_ou_fake", "https://g1.globo.com/fato-ou-fake/noticia/2026/01/01/exemplo.ghtml"),
        (ProjetoComprovaSpider, "projeto_comprova", "https://projetocomprova.com.br/publica%C3%A7%C3%B5es/exemplo/"),
        (ReutersFactCheckSpider, "reuters_fact_check", "https://www.reuters.com/fact-check/portugues/exemplo-reuters/"),
        (UolConfereSpider, "uol_confere", "https://noticias.uol.com.br/confere/ultimas-noticias/2026/01/01/exemplo.htm"),
    ]
    cleanup = TextCleanupPipeline()
    items = []
    for spider_cls, fixture_dir, url in cases:
        spider = spider_cls()
        resp = make_html_response(url, load_fixture(fixture_dir, "article.html"))
        extracted = [r for r in spider.parse_article(resp) if isinstance(r, dict)]
        assert len(extracted) == 1, f"{fixture_dir} did not emit 1 item"
        item = cleanup.process_item(extracted[0], spider)
        item["run_id"] = "fixture-run"
        items.append(item)

    suite = ExpectationSuite(
        {
            "suite_name": "fixtures_10_agencies",
            "thresholds": {
                "min_body_full_rate": 0.0,
                "min_verdict_l2_rate": 0.80,
                "min_body_char_count": 1,
            },
        }
    )
    report = suite.evaluate(items)
    assert report.success is True, report.format_text()


def _make_batch(agency_id: str, total: int, filled_verdicts: int) -> list[dict]:
    batch = []
    for idx in range(total):
        item = _valid_item(idx + 1)
        item["item_id"] = f"{agency_id}-{idx}"
        item["agency_id"] = agency_id
        item["spider"] = agency_id
        item["canonical_url"] = f"https://example.com/{agency_id}/{idx}"
        if idx >= filled_verdicts:
            item["verdict_l2"] = None
            item["verdict_source_status"] = "missing"
        batch.append(item)
    return batch


def test_agency_overrides_from_yaml_enforced() -> None:
    suite = ExpectationSuite.from_yaml("configs/expectations_v2.yaml")
    assert suite.get_threshold("agencia_lupa", "min_verdict_l2_rate") == 0.80
    assert suite.get_threshold("e_farsas", "min_verdict_l2_rate") == 0.80
    assert suite.get_threshold("afp_checamos", "min_verdict_l2_rate") == 0.90

    # agencia_lupa at 80% passes, 70% fails
    assert suite.evaluate(_make_batch("agencia_lupa", 10, 8)).success is True
    fail_lupa = suite.evaluate(_make_batch("agencia_lupa", 10, 7))
    assert fail_lupa.success is False
    verdict_res = next(r for r in fail_lupa.results if r.name == "expect_verdict_completeness")
    assert any("agencia_lupa" in d for d in verdict_res.details)

    # afp_checamos at 80% fails default 0.90 even alongside agencia_lupa at 80%
    mixed_fail = suite.evaluate(
        _make_batch("agencia_lupa", 10, 8) + _make_batch("afp_checamos", 10, 8)
    )
    assert mixed_fail.success is False

    # mixed batch with agencia_lupa 80% + afp_checamos 90% passes
    mixed_ok = suite.evaluate(
        _make_batch("agencia_lupa", 10, 8) + _make_batch("afp_checamos", 10, 9)
    )
    assert mixed_ok.success is True


def test_agency_overrides_body_completeness() -> None:
    suite = ExpectationSuite(
        {
            "thresholds": {"min_body_full_rate": 0.95, "min_body_char_count": 300},
            "agency_overrides": {
                "e_farsas": {"min_body_full_rate": 0.50, "min_body_char_count": 10}
            },
        }
    )
    items = _make_batch("e_farsas", 2, 2)
    items[0]["body_full"] = "short"
    items[0]["body_char_count"] = 5
    items[1]["body_full"] = "long enough body"
    items[1]["body_char_count"] = 16
    report = suite.evaluate(items)
    assert report.success is True
