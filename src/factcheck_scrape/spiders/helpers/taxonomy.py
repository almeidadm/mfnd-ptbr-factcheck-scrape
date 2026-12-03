"""Taxonomy extraction: topics, tags, entities, source type, language."""

from __future__ import annotations

from typing import Any

from .text import (
    clean_text,
    extract_names,
    first_text,
    meta_first,
    split_keywords,
    unique_list,
)


def extract_taxonomy(*items: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
    """Extract deduplicated ``(topics, tags, entities)`` from JSON-LD objects.

    Reads ``articleSection`` and ``about`` for ``topics``, ``keywords`` for ``tags``,
    and ``mentions`` for ``entities``, preserving first-seen order.

    Args:
        *items: JSON-LD dictionaries.

    Returns:
        Tuple ``(topics, tags, entities)`` of unique non-empty strings.

    Examples:
        >>> extract_taxonomy({"articleSection": "Economia", "keywords": "pix, fraude"})
        (['Economia'], ['pix', 'fraude'], [])
    """
    topics: list[str] = []
    tags: list[str] = []
    entities: list[str] = []

    for item in items:
        if not isinstance(item, dict):
            continue
        topics.extend(extract_names(item.get("articleSection")))
        topics.extend(extract_names(item.get("about")))
        tags.extend(split_keywords(item.get("keywords")))
        entities.extend(extract_names(item.get("mentions")))

    return (
        unique_list(topics),
        unique_list(tags),
        unique_list(entities),
    )


def extract_source_type(*items: dict[str, Any]) -> str | None:
    """Return the first non-empty ``@type`` string (joining list values with ``","``).

    Args:
        *items: JSON-LD dictionaries.

    Returns:
        Source type string, or ``None`` if absent.

    Examples:
        >>> extract_source_type({"@type": ["NewsArticle", "Report"]})
        'NewsArticle,Report'
    """
    for item in items:
        if not isinstance(item, dict):
            continue
        item_type = item.get("@type")
        if isinstance(item_type, list):
            joined = first_text(",".join(str(value) for value in item_type))
            if joined:
                return joined
        cleaned = clean_text(item_type)
        if cleaned:
            return cleaned
    return None


def extract_language(response, *items: dict[str, Any]) -> str | None:
    """Extract article language from JSON-LD ``inLanguage`` or HTML ``<html lang=...>``.

    Args:
        response: Scrapy ``Response`` object.
        *items: JSON-LD dictionaries checked before HTML ``lang`` attribute.

    Returns:
        Cleaned language tag string, or ``None`` if unavailable.
    """
    for item in items:
        if not isinstance(item, dict):
            continue
        value = clean_text(item.get("inLanguage"))
        if value:
            return value
    return meta_first(response, "html::attr(lang)")
