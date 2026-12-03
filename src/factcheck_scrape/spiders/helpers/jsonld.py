"""JSON-LD extraction, ``@graph`` flattening, and ``@type`` selection utilities."""

from __future__ import annotations

import json
from typing import Any, Iterable


def extract_jsonld(response, *, logger=None) -> list[dict[str, Any]]:
    """Extract and flatten all valid JSON-LD objects from ``response``.

    Parses every ``<script type="application/ld+json">`` block, recursively flattens
    top-level lists and ``@graph`` arrays into a flat list of dicts, and silently skips
    malformed JSON blocks (logging ``jsonld_parse_error`` at debug level when ``logger``
    is provided).

    Args:
        response: Scrapy ``Response`` object.
        logger: Optional structlog/stdlib logger for debug diagnostics.

    Returns:
        Flat list of JSON-LD dictionaries.
    """
    items: list[dict[str, Any]] = []
    scripts = response.css("script[type='application/ld+json']::text").getall()
    for raw in scripts:
        raw = raw.strip()
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            if logger:
                logger.debug("jsonld_parse_error", url=response.url)
            continue
        items.extend(_normalize_jsonld(payload))
    return items


def _normalize_jsonld(payload: Any) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    if isinstance(payload, list):
        for item in payload:
            normalized.extend(_normalize_jsonld(item))
        return normalized
    if not isinstance(payload, dict):
        return normalized

    graph = payload.get("@graph")
    if isinstance(graph, list):
        for item in graph:
            normalized.extend(_normalize_jsonld(item))
        return normalized

    normalized.append(payload)
    return normalized


def jsonld_type_matches(item: dict[str, Any], expected: str) -> bool:
    """Return ``True`` if ``item["@type"]`` equals ``expected`` or contains it as a list.

    Args:
        item: JSON-LD dictionary.
        expected: Expected ``@type`` string (e.g., ``"ClaimReview"``).

    Returns:
        Boolean match result.

    Examples:
        >>> jsonld_type_matches({"@type": ["NewsArticle", "Report"]}, "Report")
        True
        >>> jsonld_type_matches({"@type": "WebPage"}, "Article")
        False
    """
    item_type = item.get("@type")
    if isinstance(item_type, list):
        return expected in item_type
    return item_type == expected


def pick_jsonld(items: Iterable[dict[str, Any]], *expected_types: str) -> dict[str, Any]:
    """Select the first JSON-LD object matching ``expected_types`` in priority order.

    Fallback invariant: if no item matches any of ``expected_types``, returns the first
    item (``collected[0]``) rather than ``{}``; returns ``{}`` only when ``items`` is empty.

    Args:
        items: Iterable of JSON-LD dictionaries.
        *expected_types: ``@type`` names ordered from highest to lowest priority.

    Returns:
        Matching JSON-LD dict, ``collected[0]`` on fallback, or ``{}`` if empty.

    Examples:
        >>> pick_jsonld([{"@type": "WebPage"}, {"@type": "ClaimReview"}], "ClaimReview")
        {'@type': 'ClaimReview'}
        >>> pick_jsonld([{"@type": "WebPage"}], "ClaimReview")
        {'@type': 'WebPage'}
        >>> pick_jsonld([], "ClaimReview")
        {}
    """
    collected = list(items)
    for expected in expected_types:
        for item in collected:
            if jsonld_type_matches(item, expected):
                return item
    return collected[0] if collected else {}
