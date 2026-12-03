"""Offline deterministic re-parser over RawArchive snapshots."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from scrapy.http import HtmlResponse
from scrapy.spiderloader import SpiderLoader

from .pipelines import FactCheckPipeline
from .raw_archive import RawArchive
from .runner import build_settings
from .text_cleanup import TextCleanupPipeline
from .utils import generate_run_id


def reparse_from_raw(
    data_dir: Path | str,
    *,
    run_id: str | None = None,
    agency_id: str | None = None,
) -> dict[str, Any]:
    """Re-parse archived raw HTML snapshots offline without network requests.

    Runs ``TextCleanupPipeline`` and ``FactCheckPipeline`` in ``backfill`` mode with
    ``ignore_existing_seen_state=True``, preserving each snapshot's ``raw_sha256``.

    Args:
        data_dir: Base data directory containing ``raw/``.
        run_id: Optional run ID (defaults to ``reparse-<generated_id>``).
        agency_id: Optional agency filter.

    Returns:
        Summary dictionary with ``run_id``, ``processed``, ``stored``, and ``errors``.
    """
    data_path = Path(data_dir)
    resolved_run_id = run_id or f"reparse-{generate_run_id()}"
    settings = build_settings(
        data_path,
        resolved_run_id,
        ignore_existing_seen_state=True,
    )
    loader = SpiderLoader(settings)
    by_agency_id: dict[str, Any] = {}
    for name in loader.list():
        cls = loader.load(name)
        by_agency_id[getattr(cls, "agency_id", name)] = cls
        by_agency_id.setdefault(name, cls)
    archive = RawArchive(data_path)

    spiders_cache: dict[str, Any] = {}
    pipelines_cache: dict[str, tuple[TextCleanupPipeline, FactCheckPipeline]] = {}

    processed = 0
    stored = 0
    errors = 0

    for record in archive.iter_records(agency_id=agency_id):
        if record.agency_id not in spiders_cache:
            spider_cls = by_agency_id.get(record.agency_id) or loader.load(record.agency_id)
            spider = spider_cls()
            spider.settings = settings
            spiders_cache[record.agency_id] = spider

            cleanup = TextCleanupPipeline()
            pipe = FactCheckPipeline(
                data_dir=str(data_path),
                run_id=resolved_run_id,
                ignore_existing_seen_state=True,
                mode="backfill",
            )
            pipe.open_spider(spider)
            pipelines_cache[record.agency_id] = (cleanup, pipe)

        spider = spiders_cache[record.agency_id]
        cleanup, pipe = pipelines_cache[record.agency_id]
        raw_bytes = archive.load_html(record)
        response = HtmlResponse(
            url=record.final_url,
            body=raw_bytes,
            status=record.http_status,
            encoding="utf-8",
        )

        for result in spider.parse_article(response):
            if not isinstance(result, dict):
                continue
            processed += 1
            result["raw_sha256"] = record.raw_sha256
            try:
                cleaned = cleanup.process_item(result, spider)
                pipe.process_item(cleaned, spider)
                stored += 1
            except Exception:
                errors += 1

    for spider_name, (_, pipe) in pipelines_cache.items():
        pipe.close_spider(spiders_cache[spider_name])

    return {
        "run_id": resolved_run_id,
        "processed": processed,
        "stored": stored,
        "errors": errors,
    }
