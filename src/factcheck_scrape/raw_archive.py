"""Append-only compressed raw HTML + JSON-LD archive (tier=internal)."""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .utils import compute_sha256_bytes, make_item_id, utc_now_iso


@dataclass(frozen=True)
class RawRecord:
    """Immutable metadata pointer to an archived ``.html.gz`` snapshot and ``.meta.json``."""

    agency_id: str
    item_id: str
    source_url: str
    final_url: str
    http_status: int
    fetched_at: str
    raw_sha256: str
    html_path: Path
    meta_path: Path
    jsonld_raw: list[dict[str, Any]]


class RawArchive:
    """Stores immutable compressed HTML snapshots + metadata envelopes."""

    def __init__(self, data_dir: Path | str = "data") -> None:
        """Initialize the archive rooted at ``<data_dir>/raw``.

        Args:
            data_dir: Base data directory (default: ``"data"``).
        """
        self.data_dir = Path(data_dir)
        self.raw_root = self.data_dir / "raw"

    def save(
        self,
        *,
        agency_id: str,
        canonical_url: str,
        source_url: str,
        final_url: str,
        http_status: int,
        raw_bytes: bytes,
        jsonld_raw: list[dict[str, Any]] | None = None,
        fetched_at: str | None = None,
    ) -> RawRecord:
        """Persist an immutable ``.html.gz`` + ``.meta.json`` snapshot if not already present.

        Files are written under ``<raw_root>/<agency_id>/<YYYY>/<MM>/<item_id>_<sha[:12]>.*``
        (UTC year/month). Existing files are never overwritten (append-only).

        Args:
            agency_id: Normalized agency identifier.
            canonical_url: Canonicalized article URL.
            source_url: Initial requested URL.
            final_url: Final URL after redirects.
            http_status: HTTP status code.
            raw_bytes: Raw HTML response bytes.
            jsonld_raw: Optional extracted JSON-LD objects.
            fetched_at: Optional UTC ISO-8601 timestamp (defaults to ``utc_now_iso()``).

        Returns:
            ``RawRecord`` pointing to the archived files.
        """
        raw_sha256 = compute_sha256_bytes(raw_bytes)
        item_id = make_item_id(agency_id, canonical_url)
        ts = fetched_at or utc_now_iso()
        now = datetime.now(timezone.utc)
        target_dir = self.raw_root / agency_id / f"{now:%Y}" / f"{now:%m}"
        target_dir.mkdir(parents=True, exist_ok=True)

        stem = f"{item_id}_{raw_sha256[:12]}"
        html_path = target_dir / f"{stem}.html.gz"
        meta_path = target_dir / f"{stem}.meta.json"

        if not html_path.exists():
            with gzip.open(html_path, "wb") as gz:
                gz.write(raw_bytes)

        if not meta_path.exists():
            envelope = {
                "agency_id": agency_id,
                "item_id": item_id,
                "canonical_url": canonical_url,
                "source_url": source_url,
                "final_url": final_url,
                "http_status": http_status,
                "fetched_at": ts,
                "raw_sha256": raw_sha256,
                "html_file": html_path.name,
                "jsonld_raw": jsonld_raw or [],
            }
            meta_path.write_text(
                json.dumps(envelope, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        return RawRecord(
            agency_id=agency_id,
            item_id=item_id,
            source_url=source_url,
            final_url=final_url,
            http_status=http_status,
            fetched_at=ts,
            raw_sha256=raw_sha256,
            html_path=html_path,
            meta_path=meta_path,
            jsonld_raw=jsonld_raw or [],
        )

    def iter_records(self, agency_id: str | None = None) -> Iterator[RawRecord]:
        """Yield archived ``RawRecord`` entries in sorted path order.

        Silently skips malformed ``.meta.json`` files or entries whose ``.html.gz``
        payload is missing.

        Args:
            agency_id: Optional agency filter; if omitted, iterates all agencies.

        Yields:
            ``RawRecord`` instances.
        """
        base = self.raw_root / agency_id if agency_id else self.raw_root
        if not base.exists():
            return
        for meta_path in sorted(base.rglob("*.meta.json")):
            try:
                data = json.loads(meta_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            html_name = data.get("html_file") or meta_path.name.replace(".meta.json", ".html.gz")
            html_path = meta_path.with_name(html_name)
            if not html_path.exists():
                continue
            yield RawRecord(
                agency_id=data["agency_id"],
                item_id=data["item_id"],
                source_url=data["source_url"],
                final_url=data.get("final_url") or data["source_url"],
                http_status=int(data.get("http_status", 200)),
                fetched_at=data.get("fetched_at", ""),
                raw_sha256=data["raw_sha256"],
                html_path=html_path,
                meta_path=meta_path,
                jsonld_raw=data.get("jsonld_raw") or [],
            )

    @staticmethod
    def load_html(record: RawRecord) -> bytes:
        """Decompress and return the raw HTML bytes for ``record``.

        Args:
            record: ``RawRecord`` whose ``html_path`` should be read.

        Returns:
            Uncompressed HTML bytes.
        """
        with gzip.open(record.html_path, "rb") as gz:
            return gz.read()
