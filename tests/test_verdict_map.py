from __future__ import annotations

import pytest

from factcheck_scrape.verdict_map import VERDICT_L2_VALUES, map_rating_to_verdict_l2


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Falso", "falso"),
        ("É #FAKE", "falso"),
        ("Não é verdade", "falso"),
        ("Verdade, mas", "enganoso_misto"),
        ("Fora de contexto", "enganoso_misto"),
        ("Distorcido", "enganoso_misto"),
        ("Exagerado", "enganoso_misto"),
        ("Impreciso", "enganoso_misto"),
        ("Insustentável", "nei"),
        ("Sem comprovação", "nei"),
        ("Não há evidências", "nei"),
        ("Verdadeiro", "verdadeiro"),
        ("Fato", "verdadeiro"),
        ("Comprovado", "verdadeiro"),
        (None, None),
        ("", None),
        ("   ", None),
    ],
)
def test_map_rating_to_verdict_l2(raw: str | None, expected: str | None) -> None:
    result = map_rating_to_verdict_l2(raw)
    assert result == expected
    if result is not None:
        assert result in VERDICT_L2_VALUES
