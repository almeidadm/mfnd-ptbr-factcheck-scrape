"""Dual-tier snapshot exporter (tier=open vs. tier=internal) + manifest + Data Card."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Literal

from .schema import SCHEMA_VERSION
from .utils import PARSER_VERSION, compute_sha256_file, get_git_commit, utc_now_iso
from .verdict_map import VERDICT_MAPPING_VERSION

OPEN_TIER_FIELDS = (
    "schema_version",
    "item_id",
    "agency_id",
    "agency_name",
    "spider",
    "source_url",
    "canonical_url",
    "published_at",
    "updated_at",
    "collected_at",
    "raw_sha256",
    "parser_version",
    "git_commit",
    "claim_source",
    "claim_is_title_duplicate",
    "spider_claim_policy",
    "rating_raw",
    "rating_scale_raw",
    "verdict_l2",
    "verdict_source_status",
    "verdict_mapping_version",
    "media_clues",
    "agency_license_tier",
)


def _iter_run_items(runs_dir: Path) -> Iterable[dict[str, Any]]:
    if not runs_dir.exists():
        return
    for run_dir in sorted(p for p in runs_dir.iterdir() if p.is_dir()):
        items_path = run_dir / "items.jsonl"
        if not items_path.exists():
            continue
        for line in items_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _to_open_record(item: dict[str, Any]) -> dict[str, Any]:
    record = {field: item.get(field) for field in OPEN_TIER_FIELDS}
    cited = item.get("cited_urls") or []
    yt_ids = sorted(
        {
            str(entry["youtube_video_id"])
            for entry in cited
            if isinstance(entry, dict) and entry.get("youtube_video_id")
        }
    )
    record["youtube_video_ids"] = yt_ids
    return record


def _build_datacard(
    *,
    version: str,
    tier: str,
    total_items: int,
    by_agency: Counter[str],
    by_verdict_l2: Counter[str],
    body_full_count: int,
    youtube_video_count: int,
    items_sha256: str,
) -> str:
    body_rate = (body_full_count / total_items * 100.0) if total_items else 0.0
    lines = [
        f"# Data Card — `{version}` (`tier={tier}`)",
        "",
        f"- **Gerado em (UTC):** {utc_now_iso()}",
        (
            f"- **Schema:** `{SCHEMA_VERSION}` | **Parser:** `{PARSER_VERSION}` "
            f"| **Verdict Map:** `{VERDICT_MAPPING_VERSION}`"
        ),
        f"- **Git commit:** `{get_git_commit()}`",
        f"- **Total de itens únicos:** {total_items}",
        f"- **Cobertura `body_full` (≥300 chars):** {body_full_count}/{total_items} ({body_rate:.1f}%)",  # noqa: E501
        f"- **IDs de YouTube extraídos (`cited_urls`):** {youtube_video_count}",
        f"- **SHA-256 (`items.jsonl`):** `{items_sha256}`",
        "",
        "## Distribuição por agência (`pt_BR`)",
        "",
        "| `agency_id` | Itens |",
        "|---|---:|",
    ]
    for agency, count in sorted(by_agency.items()):
        lines.append(f"| `{agency}` | {count} |")

    lines.extend(
        ["", "## Distribuição por `verdict_l2`", "", "| `verdict_l2` | Itens |", "|---|---:|"]
    )
    for verdict, count in sorted(by_verdict_l2.items()):
        lines.append(f"| `{verdict}` | {count} |")

    lines.extend(
        [
            "",
            "## Governança e limitações",
            "",
            (
                "- Escopo geográfico-linguístico: 10 agências brasileiras ativas em "
                "`pt_BR` (ADR-0001)."
            ),
            (
                "- `tier=open` exclui `body_full`, `body`, `summary`, "
                "`claim_reviewed_raw`, `author` e HTML bruto (`data/raw/`)."
            ),
            (
                "- Divulgação restrita a identificadores, metadados não audiovisuais "
                "e rótulos padronizados (ADR-0004; `docs/COMPLIANCE.md`)."
            ),
        ]
    )
    return "\n".join(lines) + "\n"


def export_frame(
    *,
    data_dir: Path | str = "data",
    out_dir: Path | str | None = None,
    version: str,
    tier: Literal["open", "internal"],
    agency_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Export an immutable, deduplicated snapshot in ``tier=open`` or ``tier=internal``.

    Scans all runs under ``<data_dir>/runs/`` in sorted order, keeping the latest record
    per ``item_id``. Writes ``items.jsonl``, ``datacard.md``, and ``manifest.json``
    (with SHA-256 checksums) into ``<out_dir or data_dir/exports>/<version>_<tier>/``.
    In ``tier="open"``, projects records to ``OPEN_TIER_FIELDS`` + ``youtube_video_ids``.

    Args:
        data_dir: Base data directory.
        out_dir: Optional output root directory.
        version: Release version label (e.g., ``"frame_v2_20261202"``).
        tier: ``"open"`` or ``"internal"``.
        agency_ids: Optional set of ``agency_id`` values to include.

    Returns:
        Manifest dictionary written to ``manifest.json``.

    Raises:
        FileExistsError: If the target release directory already exists (append-only).
    """
    data_path = Path(data_dir)
    target_root = Path(out_dir) if out_dir else (data_path / "exports")
    release_dir = target_root / f"{version}_{tier}"
    if release_dir.exists():
        raise FileExistsError(f"Export already exists (append-only): {release_dir}")
    release_dir.mkdir(parents=True, exist_ok=False)

    latest_by_id: dict[str, dict[str, Any]] = {}
    for item in _iter_run_items(data_path / "runs"):
        if agency_ids and item.get("agency_id") not in agency_ids:
            continue
        item_id = item.get("item_id")
        if item_id:
            latest_by_id[str(item_id)] = item

    items_path = release_dir / "items.jsonl"
    by_agency: Counter[str] = Counter()
    by_verdict_l2: Counter[str] = Counter()
    body_full_count = 0
    youtube_video_count = 0

    with items_path.open("w", encoding="utf-8") as handle:
        for item_id in sorted(latest_by_id):
            item = latest_by_id[item_id]
            by_agency[str(item.get("agency_id") or "unknown")] += 1
            by_verdict_l2[str(item.get("verdict_l2") or "missing")] += 1
            body_text = item.get("body_full") or item.get("body") or ""
            if len(str(body_text)) >= 300:
                body_full_count += 1
            cited = item.get("cited_urls") or []
            youtube_video_count += sum(
                1 for e in cited if isinstance(e, dict) and e.get("youtube_video_id")
            )
            out_record = _to_open_record(item) if tier == "open" else item
            handle.write(json.dumps(out_record, ensure_ascii=False) + "\n")

    items_sha256 = compute_sha256_file(items_path)
    datacard_path = release_dir / "datacard.md"
    datacard_path.write_text(
        _build_datacard(
            version=version,
            tier=tier,
            total_items=len(latest_by_id),
            by_agency=by_agency,
            by_verdict_l2=by_verdict_l2,
            body_full_count=body_full_count,
            youtube_video_count=youtube_video_count,
            items_sha256=items_sha256,
        ),
        encoding="utf-8",
    )

    manifest = {
        "version": version,
        "tier": tier,
        "created_at": utc_now_iso(),
        "schema_version": SCHEMA_VERSION,
        "parser_version": PARSER_VERSION,
        "verdict_mapping_version": VERDICT_MAPPING_VERSION,
        "git_commit": get_git_commit(),
        "total_items": len(latest_by_id),
        "by_agency": dict(sorted(by_agency.items())),
        "by_verdict_l2": dict(sorted(by_verdict_l2.items())),
        "artifacts": {
            "items.jsonl": items_sha256,
            "datacard.md": compute_sha256_file(datacard_path),
        },
    }
    manifest_path = release_dir / "manifest.json"
    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    manifest_path.write_text(manifest_text, encoding="utf-8")
    return manifest
