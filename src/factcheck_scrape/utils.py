"""Pure utility functions for timestamps, URL canonicalization, IDs, hashing, and Git metadata."""

from __future__ import annotations

import hashlib
import subprocess
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Iterable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

PARSER_VERSION = "2.0.0"

TRACKING_PARAMS_EXACT = {
    "fbclid",
    "gclid",
    "igshid",
    "mc_cid",
    "mc_eid",
    "ref",
}


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO-8601 string truncated to whole seconds.

    Returns:
        ISO-8601 formatted UTC timestamp with ``+00:00`` offset and ``microsecond=0``.
    """
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def generate_run_id() -> str:
    """Generate a unique run identifier combining UTC timestamp and an 8-hex UUID4 suffix.

    Returns:
        Run ID in ``<YYYYMMDDTHHMMSSZ>-<8-hex>`` format.
    """
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    random_part = uuid.uuid4().hex[:8]
    return f"{now}-{random_part}"


def canonicalize_url(url: str) -> str:
    """Normalize a URL by stripping tracking parameters, fragments, and trailing slashes.

    Lowercases scheme (defaulting to ``"https"`` when empty) and netloc, strips a trailing
    slash from non-root paths, drops ``utm_*`` and ``TRACKING_PARAMS_EXACT`` query keys
    (case-insensitively), preserves blank query values, sorts remaining query parameters,
    and removes fragments.

    Args:
        url: Input URL string.

    Returns:
        Canonicalized URL, or ``""`` unchanged if ``url`` is empty.

    Examples:
        >>> canonicalize_url("HTTPS://Example.COM/news/?utm_source=x&b=2&a=1#top")
        'https://example.com/news?a=1&b=2'
        >>> canonicalize_url("")
        ''
    """
    if not url:
        return url
    parts = urlsplit(url)
    scheme = parts.scheme.lower() or "https"
    netloc = parts.netloc.lower()
    path = parts.path or "/"
    if path != "/" and path.endswith("/"):
        path = path[:-1]

    query_params = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        key_lower = key.lower()
        if key_lower.startswith("utm_"):
            continue
        if key_lower in TRACKING_PARAMS_EXACT:
            continue
        query_params.append((key, value))

    query_params.sort()
    query = urlencode(query_params)
    return urlunsplit((scheme, netloc, path, query, ""))


def make_item_id(agency_id: str, canonical_url: str) -> str:
    """Compute a deterministic item identifier from ``agency_id`` and ``canonical_url``.

    Args:
        agency_id: Normalized agency identifier.
        canonical_url: Canonicalized article URL.

    Returns:
        64-character lowercase hexadecimal SHA-256 digest of ``f"{agency_id}|{canonical_url}"``.

    Examples:
        >>> len(make_item_id("aos_fatos", "https://www.aosfatos.org/noticias/x"))
        64
    """
    raw = f"{agency_id}|{canonical_url}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def ensure_list(value: str | Iterable[str] | None) -> list[str]:
    """Coerce ``None``, a single string, or an iterable of strings into a ``list[str]``.

    Args:
        value: Input value to normalize.

    Returns:
        ``[]`` for ``None``, ``[value]`` for ``str``, or ``list(value)`` for other iterables.

    Examples:
        >>> ensure_list(None)
        []
        >>> ensure_list("tag")
        ['tag']
        >>> ensure_list(("a", "b"))
        ['a', 'b']
    """
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)


def compute_sha256_bytes(data: bytes) -> str:
    """Compute the lowercase hexadecimal SHA-256 digest of raw bytes.

    Args:
        data: Input byte sequence.

    Returns:
        64-character lowercase hexadecimal SHA-256 digest.

    Examples:
        >>> compute_sha256_bytes(b"abc")[:8]
        'ba7816bf'
    """
    return hashlib.sha256(data).hexdigest()


def compute_sha256_file(path: Path) -> str:
    """Compute the SHA-256 digest of a file using streaming 64 KiB reads.

    Args:
        path: Path to the file to hash.

    Returns:
        64-character lowercase hexadecimal SHA-256 digest.

    Raises:
        OSError: If ``path`` does not exist or cannot be read.
    """
    hasher = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


@lru_cache(maxsize=1)
def get_git_commit() -> str:
    """Return the short ``HEAD`` Git commit hash for the repository, cached per process.

    Executes ``git rev-parse --short HEAD`` with a 2-second timeout. Falls back to
    ``"unknown"`` if Git is unavailable or the package is not inside a Git repository.

    Returns:
        Short Git commit SHA string, or ``"unknown"`` on failure.
    """
    try:
        repo_root = Path(__file__).resolve().parents[2]
        result = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=2,
        )
        commit = result.stdout.strip()
        return commit or "unknown"
    except Exception:
        return "unknown"
