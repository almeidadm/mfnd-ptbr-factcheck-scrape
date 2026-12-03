"""Declarative mapping from raw agency ratings/verdicts to the 4-level L2 scale.

Rules are loaded lazily from ``verdict_map_v1.json`` (``VERDICT_MAPPING_VERSION``),
compiled once, and cached in ``_COMPILED_RULES``. Rules are evaluated top-to-bottom so
negation phrases and mixed labels take precedence over bare ``falso``/``verdadeiro``.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Optional

VERDICT_MAPPING_VERSION = "verdict_map_v1.0"
VERDICT_L2_VALUES = ("verdadeiro", "enganoso_misto", "falso", "nei")

_MAP_PATH = Path(__file__).with_name("verdict_map_v1.json")
_COMPILED_RULES: list[tuple[str, tuple[re.Pattern[str], ...]]] | None = None


def _strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _normalize_rating(value: str) -> str:
    lowered = _strip_accents(value.lower())
    cleaned = re.sub(r"[^\w\s,]", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def _load_rules() -> list[tuple[str, tuple[re.Pattern[str], ...]]]:
    global _COMPILED_RULES
    if _COMPILED_RULES is None:
        payload = json.loads(_MAP_PATH.read_text(encoding="utf-8"))
        rules: list[tuple[str, tuple[re.Pattern[str], ...]]] = []
        for entry in payload.get("rules", []):
            verdict_l2 = str(entry["verdict_l2"])
            compiled = tuple(re.compile(p) for p in entry.get("patterns", []))
            rules.append((verdict_l2, compiled))
        _COMPILED_RULES = rules
    return _COMPILED_RULES


def map_rating_to_verdict_l2(rating_raw: Optional[str]) -> Optional[str]:
    """Map a raw agency rating/verdict string to the 4-level ``verdict_l2`` scale.

    Strips Unicode combining accents, lowercases, removes non-word/non-comma punctuation,
    and returns the first matching ``verdict_l2`` label from ``verdict_map_v1.json``.

    Args:
        rating_raw: Raw rating or verdict string from an agency.

    Returns:
        One of ``"verdadeiro"``, ``"enganoso_misto"``, ``"falso"``, ``"nei"``, or
        ``None`` if ``rating_raw`` is falsy, normalizes to empty, or matches no rule.

    Examples:
        >>> map_rating_to_verdict_l2("Não é verdade")
        'falso'
        >>> map_rating_to_verdict_l2("Verdade, mas")
        'enganoso_misto'
        >>> map_rating_to_verdict_l2("Insustentável")
        'nei'
        >>> map_rating_to_verdict_l2("Verdadeiro")
        'verdadeiro'
        >>> map_rating_to_verdict_l2("desconhecido") is None
        True
    """
    if not rating_raw:
        return None
    normalized = _normalize_rating(str(rating_raw))
    if not normalized:
        return None
    for verdict_l2, patterns in _load_rules():
        if any(pattern.search(normalized) for pattern in patterns):
            return verdict_l2
    return None
