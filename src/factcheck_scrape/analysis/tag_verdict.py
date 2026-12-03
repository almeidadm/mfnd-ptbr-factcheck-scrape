"""Extract verdict labels from tags when structured verdict data is missing.

Some fact-checking agencies embed verdict information in their article tags
or WordPress categories rather than in ClaimReview JSON-LD.  This module
provides per-spider mappings that recover those verdicts during the
post-processing phase, without re-scraping.

Supported spiders:
- agencia_lupa:  tags contain direct verdict labels (Falso, Verdadeiro, ...)
- e_farsas:      WordPress categories include verdict terms (falso, farsa, ...)
- publico:       tags include verdict keywords (Falso, Verdadeiro, ...)
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any


def _normalize_tag_key(tag: str) -> str:
    """Normalize a tag string to a lowercase, accent-free key for matching."""

    text = unicodedata.normalize("NFKD", tag.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


# Per-spider maps: normalized tag key -> canonical verdict label.
# Only defined for spiders where tags are known to contain verdict information.
# The canonical labels are chosen to match the vocabulary already handled by
# ``normalize_standard_label`` in ``processing.py``.
_TAG_VERDICT_MAPS: dict[str, dict[str, str]] = {
    "agencia_lupa": {
        "falso": "Falso",
        "verdadeiro": "Verdadeiro",
        "exagerado": "Exagerado",
        "contraditorio": "Contraditório",
        "subestimado": "Subestimado",
        "errado": "Errado",
        "impreciso": "Impreciso",
        "inconclusivo": "Inconclusivo",
        "insustentavel": "Insustentável",
        "nao_e_bem_assim": "Não é bem assim",
        "de_olho": "De olho",
    },
    "e_farsas": {
        "falso": "Falso",
        "farsa": "Falso",
        "mentira": "Falso",
        "fake": "Falso",
        "boato": "Falso",
        "hoax": "Falso",
        "montagem": "Falso",
        "verdade": "Verdadeiro",
        "verdadeiro": "Verdadeiro",
        "impreciso": "Impreciso",
        "errado": "Errado",
        "verdade_mas": "Verdadeiro, mas",
    },
    "publico": {
        "falso": "Falso",
        "verdadeiro": "Verdadeiro",
        "errado": "Errado",
        "impreciso": "Impreciso",
        "verdadeiro_mas": "Verdadeiro, mas",
    },
}

SUPPORTED_SPIDERS: frozenset[str] = frozenset(_TAG_VERDICT_MAPS)


def extract_verdict_from_tags(
    item: dict[str, Any],
    spider: str,
) -> str | None:
    """Return a verdict label inferred from item tags, or None.

    Only attempts extraction for spiders listed in ``SUPPORTED_SPIDERS``.
    Scans the ``tags`` list in order and returns the canonical verdict label
    for the first tag that matches a known verdict key.
    """

    verdict_map = _TAG_VERDICT_MAPS.get(spider)
    if verdict_map is None:
        return None

    tags: list[str] = item.get("tags") or []
    matched: list[str] = []
    for tag in tags:
        key = _normalize_tag_key(tag)
        verdict = verdict_map.get(key)
        if verdict is not None and verdict not in matched:
            matched.append(verdict)

    # Roundup articles tag several *distinct* verdict selos (empirically ~80% of
    # agencia_lupa tag-recovered items). Returning the first match would stamp an
    # arbitrary single verdict on a multi-claim piece and skew the aggregate
    # distribution. Only resolve when exactly one distinct verdict is present;
    # synonyms collapsing to the same canonical label (e_farsas falso/farsa/boato)
    # count as one. Conflicting verdicts resolve to None (treated as missing).
    if len(matched) == 1:
        return matched[0]
    return None
