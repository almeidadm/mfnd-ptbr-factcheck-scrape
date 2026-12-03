"""Deterministic extraction of cited URLs (incl. YouTube IDs) and media clues."""

from __future__ import annotations

import re
from typing import Any, Iterable
from urllib.parse import parse_qs, urljoin, urlsplit

from .utils import canonicalize_url

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

_MEDIA_CLUE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("video", re.compile(r"\b(v[ií]deo|grava[cç][aã]o|clipe|reels|tiktok|shorts|youtube)\b", re.I)),
    ("audio", re.compile(r"\b([aá]udio|voz|grava[cç][aã]o de voz|whatsapp.*áudio)\b", re.I)),
    ("image", re.compile(r"\b(imagem|foto|fotografia|montagem|deepfake)\b", re.I)),
    ("chart", re.compile(r"\b(gr[aá]fico|tabela|planilha|infogr[aá]fico)\b", re.I)),
    ("screenshot", re.compile(r"\b(print|captura de tela|screenshot)\b", re.I)),
    (
        "cloned_site",
        re.compile(r"\b(site falso|site clone|p[aá]gina falsa|dom[ií]nio falso)\b", re.I),
    ),
)


def extract_youtube_video_id(url: str) -> str | None:
    """Extract a valid 11-char YouTube video ID from standard, short, embed, or live URLs.

    Args:
        url: Candidate URL string.

    Returns:
        11-character YouTube video ID, or ``None`` if not a valid YouTube video URL.

    Examples:
        >>> extract_youtube_video_id("https://youtu.be/dQw4w9WgXcQ")
        'dQw4w9WgXcQ'
        >>> extract_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        'dQw4w9WgXcQ'
        >>> extract_youtube_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ")
        'dQw4w9WgXcQ'
        >>> extract_youtube_video_id("https://example.com/video") is None
        True
    """
    if not url:
        return None
    parsed = urlsplit(url.strip())
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host.startswith("m."):
        host = host[2:]

    candidate: str | None = None
    if host == "youtu.be":
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            candidate = parts[0]
    elif host in {"youtube.com", "youtube-nocookie.com"}:
        if parsed.path == "/watch":
            qs = parse_qs(parsed.query)
            vals = qs.get("v")
            if vals:
                candidate = vals[0]
        else:
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live", "v"}:
                candidate = parts[1]

    if candidate and _YOUTUBE_ID_RE.match(candidate):
        return candidate
    return None


def classify_platform(url: str) -> str:
    """Classify a cited URL into a normalized platform label.

    Args:
        url: Candidate URL string.

    Returns:
        Platform label (``youtube_short``, ``youtube_video``, ``instagram``, ``tiktok``,
        ``x_twitter``, ``facebook``, ``whatsapp``, ``telegram``, ``kwai``, or ``other``).

    Examples:
        >>> classify_platform("https://www.youtube.com/shorts/abc12345678")
        'youtube_short'
        >>> classify_platform("https://x.com/user/status/1")
        'x_twitter'
    """
    if not url:
        return "other"
    parsed = urlsplit(url.strip())
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host.startswith("m."):
        host = host[2:]

    if host in {"youtube.com", "youtu.be", "youtube-nocookie.com"}:
        if "/shorts/" in parsed.path:
            return "youtube_short"
        return "youtube_video"
    if "instagram.com" in host:
        return "instagram"
    if "tiktok.com" in host:
        return "tiktok"
    if host in {"twitter.com", "x.com"}:
        return "x_twitter"
    if "facebook.com" in host or host == "fb.watch":
        return "facebook"
    if "whatsapp.com" in host or host == "wa.me":
        return "whatsapp"
    if host in {"t.me", "telegram.me", "telegram.org"}:
        return "telegram"
    if "kwai.com" in host:
        return "kwai"
    return "other"


def _is_http_url(url: str) -> bool:
    parsed = urlsplit(url.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _is_agency_domain(url: str, agency_domains: set[str]) -> bool:
    if not agency_domains:
        return False
    host = urlsplit(url).netloc.lower()
    return any(host == dom or host.endswith(f".{dom}") for dom in agency_domains)


def _iter_appearance_urls(claim_review: dict[str, Any]) -> Iterable[str]:
    item_reviewed = claim_review.get("itemReviewed")
    if not isinstance(item_reviewed, dict):
        return
    for key in ("appearance", "firstAppearance"):
        val = item_reviewed.get(key)
        entries = val if isinstance(val, list) else [val]
        for entry in entries:
            if isinstance(entry, str):
                yield entry
            elif isinstance(entry, dict):
                for ukey in ("url", "@id", "mainEntityOfPage"):
                    uval = entry.get(ukey)
                    if isinstance(uval, str):
                        yield uval


def extract_cited_urls(
    response,
    *jsonld_items: dict[str, Any],
    agency_domains: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    """Extract deduplicated external cited URLs from ClaimReview, embeds, and article body.

    Candidates are collected in precedence order (``claimreview_appearance`` > ``embed``
    > ``body_link``), filtered to HTTP(S) URLs outside ``agency_domains``, and
    deduplicated by ``canonical_url``.

    Args:
        response: Scrapy ``Response`` (or ``None`` when only JSON-LD is available).
        *jsonld_items: JSON-LD dictionaries to inspect for ``itemReviewed.appearance``.
        agency_domains: Domains belonging to the agency itself to exclude.

    Returns:
        List of dicts with ``url``, ``canonical_url``, ``platform``,
        ``youtube_video_id``, and ``link_origin``.
    """
    domains = {d.lower().lstrip(".") for d in (agency_domains or ()) if d}
    candidates: list[tuple[str, str]] = []

    for item in jsonld_items:
        if isinstance(item, dict):
            for raw_url in _iter_appearance_urls(item):
                candidates.append((raw_url, "claimreview_appearance"))

    if response is not None:
        for src in response.css("iframe::attr(src)").getall():
            candidates.append((urljoin(response.url, src), "embed"))
        for href in response.css(
            "article a::attr(href), main a::attr(href), p a::attr(href)"
        ).getall():
            candidates.append((urljoin(response.url, href), "body_link"))

    results: list[dict[str, Any]] = []
    seen_canonical: set[str] = set()
    for raw_url, origin in candidates:
        if not raw_url or not _is_http_url(raw_url):
            continue
        if _is_agency_domain(raw_url, domains):
            continue
        canon = canonicalize_url(raw_url)
        if canon in seen_canonical:
            continue
        seen_canonical.add(canon)
        results.append(
            {
                "url": raw_url,
                "canonical_url": canon,
                "platform": classify_platform(raw_url),
                "youtube_video_id": extract_youtube_video_id(raw_url),
                "link_origin": origin,
            }
        )
    return results


def extract_media_clues(
    title: str | None = None,
    summary: str | None = None,
    body_full: str | None = None,
    cited_urls: Iterable[dict[str, Any]] | None = None,
) -> list[str]:
    """Infer deterministic media clues from text and cited URLs.

    Matches Portuguese media-type regexes across ``title``, ``summary``, and
    ``body_full``, adds ``"video"`` when any cited URL is on YouTube/TikTok/Kwai, and
    falls back to ``["text"]`` when no clues match non-empty text.

    Args:
        title: Article title.
        summary: Article summary.
        body_full: Full article body text.
        cited_urls: Iterable of cited URL dicts produced by ``extract_cited_urls()``.

    Returns:
        Sorted list of unique media clue strings.

    Examples:
        >>> extract_media_clues(title="Circula vídeo e foto falsa")
        ['image', 'video']
        >>> extract_media_clues(title="Nota oficial sem mídia")
        ['text']
    """
    clues: set[str] = set()
    combined = " ".join(part for part in (title, summary, body_full) if part)
    for clue, pattern in _MEDIA_CLUE_PATTERNS:
        if pattern.search(combined):
            clues.add(clue)

    for entry in cited_urls or ():
        platform = entry.get("platform")
        if platform in {"youtube_video", "youtube_short", "tiktok", "kwai"}:
            clues.add("video")

    if not clues and combined.strip():
        clues.add("text")
    return sorted(clues)
