"""Text cleanup pipeline — normalizes text fields before storage.

Registered at priority 200 (runs before FactCheckPipeline at 300).
Applies: html.unescape, mojibake repair, NFKC normalization, whitespace collapse.
"""

from __future__ import annotations

import html
import re
import unicodedata
from typing import Any

MOJIBAKE_MARKERS = ("\u00c3", "\u00c2", "\u00e2", "\ufffd")

TEXT_FIELDS = {
    "title",
    "claim",
    "claim_reviewed_raw",
    "summary",
    "verdict",
    "rating",
    "rating_raw",
    "author",
    "body",
    "body_full",
    "language",
    "country",
    "source_type",
}

LIST_TEXT_FIELDS = {
    "topics",
    "tags",
    "entities",
}


def clean_stored_text(value: Any) -> str | None:
    """Normalize a raw text value for storage.

    Applies HTML entity unescaping, conservative ``latin-1`` -> ``utf-8`` mojibake repair
    (accepted only if the count of ``MOJIBAKE_MARKERS`` strictly decreases), Unicode
    ``NFKC`` normalization, ``\\xa0`` replacement, and whitespace collapse.

    Args:
        value: Input value to clean.

    Returns:
        Cleaned non-empty string, or ``None`` if ``value`` is ``None`` or whitespace-only.

    Examples:
        >>> clean_stored_text("  Ol&aacute;\\xa0mundo  ")
        'Olá mundo'
        >>> clean_stored_text("   ") is None
        True
    """
    if value is None:
        return None
    text = str(value)
    text = html.unescape(text)
    text = _maybe_fix_mojibake(text)
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text if text else None


def _maybe_fix_mojibake(text: str) -> str:
    if not any(marker in text for marker in MOJIBAKE_MARKERS):
        return text
    try:
        candidate = text.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return text
    return candidate if _mojibake_score(candidate) < _mojibake_score(text) else text


def _mojibake_score(text: str) -> int:
    return sum(text.count(marker) for marker in MOJIBAKE_MARKERS)


class TextCleanupPipeline:
    """Scrapy pipeline that normalizes text and list fields on every item."""

    def process_item(self, item: dict[str, Any], spider) -> dict[str, Any]:
        """Clean text/list fields on ``item`` in place and recompute ``body_char_count``.

        Mutates ``item`` in place: cleans present keys in ``TEXT_FIELDS``, cleans and drops
        empty entries from list values in ``LIST_TEXT_FIELDS``, and sets
        ``item["body_char_count"] = len(item.get("body_full") or "")`` when
        ``"body_full"`` is present.

        Args:
            item: Item dictionary yielded by a spider.
            spider: Active Scrapy spider instance (unused, required by Scrapy protocol).

        Returns:
            The mutated ``item`` dictionary.
        """
        for field in TEXT_FIELDS:
            if field in item:
                item[field] = clean_stored_text(item[field])

        for field in LIST_TEXT_FIELDS:
            raw = item.get(field)
            if isinstance(raw, list):
                cleaned = []
                for v in raw:
                    c = clean_stored_text(v)
                    if c:
                        cleaned.append(c)
                item[field] = cleaned

        if "body_full" in item:
            item["body_char_count"] = len(item.get("body_full") or "")

        return item
