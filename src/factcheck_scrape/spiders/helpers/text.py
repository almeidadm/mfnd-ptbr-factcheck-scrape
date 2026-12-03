"""Pure text, list, and HTML meta extraction utilities shared across spiders."""

from __future__ import annotations

from typing import Any, Iterable
from urllib.parse import urlsplit

from ...utils import ensure_list

PLACEHOLDER_PUBLISHED_AT_VALUES = frozenset({"-", "\u2013", "\u2014"})


def clean_text(value: Any) -> str | None:
    """Convert ``value`` to a stripped string with collapsed internal whitespace.

    Args:
        value: Input value to clean.

    Returns:
        Cleaned non-empty string, or ``None`` if ``value`` is ``None`` or whitespace-only.

    Examples:
        >>> clean_text("  a   b\\n c ")
        'a b c'
        >>> clean_text(None) is None
        True
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return " ".join(text.split())


def first_text(*values: Any) -> str | None:
    """Return the first non-empty cleaned string across positional arguments.

    Flattens one level of ``list`` or ``tuple`` arguments.

    Args:
        *values: Candidate values or sequences of values.

    Returns:
        First non-empty cleaned string, or ``None`` if all candidates are empty.

    Examples:
        >>> first_text(None, ["", "  ok  "], "fallback")
        'ok'
    """
    for value in values:
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            for item in value:
                cleaned = clean_text(item)
                if cleaned:
                    return cleaned
            continue
        cleaned = clean_text(value)
        if cleaned:
            return cleaned
    return None


def is_probable_url(value: Any) -> bool:
    """Return ``True`` if ``value`` parses as an HTTP(S) URL with a non-empty netloc.

    Args:
        value: Candidate URL value.

    Returns:
        Boolean indicating whether ``value`` looks like an HTTP/HTTPS URL.

    Examples:
        >>> is_probable_url("https://example.com/a")
        True
        >>> is_probable_url("not a url")
        False
    """
    cleaned = clean_text(value)
    if not cleaned:
        return False
    parsed = urlsplit(cleaned)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def is_placeholder_published_at(value: Any) -> bool:
    """Return ``True`` if ``value`` is a known placeholder dash for ``published_at``.

    Args:
        value: Candidate ``published_at`` value.

    Returns:
        ``True`` if cleaned ``value`` is in ``PLACEHOLDER_PUBLISHED_AT_VALUES``.

    Examples:
        >>> is_placeholder_published_at("—")
        True
        >>> is_placeholder_published_at("2026-12-02")
        False
    """
    cleaned = clean_text(value)
    if not cleaned:
        return False
    return cleaned in PLACEHOLDER_PUBLISHED_AT_VALUES


def listify(value: Any) -> list[Any]:
    """Wrap a scalar value into a list while passing ``list`` through unchanged.

    Args:
        value: ``None``, a ``list``, or a scalar value.

    Returns:
        ``[]`` for ``None``, ``value`` itself if already a ``list``, or ``[value]``.

    Examples:
        >>> listify(None)
        []
        >>> listify("x")
        ['x']
    """
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def unique_list(values: Iterable[str]) -> list[str]:
    """Clean, drop empty entries, and deduplicate strings while preserving order.

    Args:
        values: Iterable of string values.

    Returns:
        Order-preserving list of unique non-empty cleaned strings.

    Examples:
        >>> unique_list([" a ", "", "b", "a"])
        ['a', 'b']
    """
    seen: set[str] = set()
    unique: list[str] = []
    for value in values:
        cleaned = clean_text(value)
        if not cleaned:
            continue
        if cleaned in seen:
            continue
        seen.add(cleaned)
        unique.append(cleaned)
    return unique


def extract_names(value: Any) -> list[str]:
    """Extract unique non-empty names from strings or dicts (``name`` then ``headline``).

    Args:
        value: String, dict, or list of strings/dicts.

    Returns:
        Order-preserving list of unique extracted names.

    Examples:
        >>> extract_names([{"name": "Ana"}, {"headline": "Economia"}, "Ana"])
        ['Ana', 'Economia']
    """
    names: list[str] = []
    for item in listify(value):
        if isinstance(item, dict):
            name = first_text(item.get("name"), item.get("headline"))
            if name:
                names.append(name)
            continue
        cleaned = clean_text(item)
        if cleaned:
            names.append(cleaned)
    return unique_list(names)


def split_keywords(value: Any) -> list[str]:
    """Split comma-separated keyword strings or iterables into unique cleaned tokens.

    Args:
        value: ``None``, comma-separated string, or iterable of strings.

    Returns:
        Order-preserving list of unique non-empty keyword strings.

    Examples:
        >>> split_keywords("economia, inflação, economia")
        ['economia', 'inflação']
    """
    parts: list[str] = []
    for item in ensure_list(value):
        if item is None:
            continue
        for part in str(item).split(","):
            cleaned = clean_text(part)
            if cleaned:
                parts.append(cleaned)
    return unique_list(parts)


def extract_label_prefix_before_colon(value: Any) -> str | None:
    """Return the cleaned substring before the first ``":"``, or ``None`` if absent/empty.

    Args:
        value: Input string.

    Returns:
        Cleaned prefix before ``":"``, or ``None``.

    Examples:
        >>> extract_label_prefix_before_colon("Falso: texto")
        'Falso'
        >>> extract_label_prefix_before_colon("sem dois pontos") is None
        True
    """
    cleaned = clean_text(value)
    if not cleaned or ":" not in cleaned:
        return None
    prefix = cleaned.split(":", 1)[0]
    return clean_text(prefix)


def extract_text_after_colon(value: Any) -> str | None:
    """Return the cleaned substring after the first ``":"``, or ``None`` if absent/empty.

    Args:
        value: Input string.

    Returns:
        Cleaned suffix after ``":"``, or ``None``.

    Examples:
        >>> extract_text_after_colon("Falso: texto aqui")
        'texto aqui'
        >>> extract_text_after_colon("Falso:") is None
        True
    """
    cleaned = clean_text(value)
    if not cleaned or ":" not in cleaned:
        return None
    suffix = cleaned.split(":", 1)[1]
    return clean_text(suffix)


def meta_first(response, *selectors: str) -> str | None:
    """Evaluate Scrapy CSS selectors in order and return the first non-empty cleaned match.

    Args:
        response: Scrapy ``Response`` object.
        *selectors: CSS selector strings (e.g., ``"meta[property='og:title']::attr(content)"``).

    Returns:
        First non-empty cleaned string, or ``None`` if no selector matches.
    """
    for selector in selectors:
        value = response.css(selector).get()
        cleaned = clean_text(value)
        if cleaned:
            return cleaned
    return None
