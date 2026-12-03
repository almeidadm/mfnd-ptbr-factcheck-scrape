from __future__ import annotations

import json
from pathlib import Path

import pytest

from factcheck_scrape.exporter import export_frame
from factcheck_scrape.quality import analyze_items, evaluate_slas


def test_quality_v2_and_slas() -> None:
    items = [
        {
            "spider": "agencia_lupa",
            "body_full": "x" * 350,
            "verdict_l2": "falso",
            "claim_is_title_duplicate": False,
            "cited_urls": [{"youtube_video_id": "dQw4w9WgXcQ"}],
        }
    ]
    q = analyze_items(items)
    assert q["agencia_lupa"].body_full_rate == 1.0
    assert q["agencia_lupa"].verdict_l2_fill_rate == 1.0
    assert q["agencia_lupa"].youtube_links_count == 1
    assert evaluate_slas(q) == []

    bad_q = analyze_items([{"spider": "lupa", "body_full": "curto", "verdict_l2": None}])
    violations = evaluate_slas(bad_q)
    assert len(violations) == 2


def test_export_frame_dual_tier_and_append_only(tmp_path: Path) -> None:
    run_dir = tmp_path / "runs" / "run-001"
    run_dir.mkdir(parents=True)
    record = {
        "schema_version": "2.0.0",
        "item_id": "id1",
        "agency_id": "agencia_lupa",
        "agency_name": "Agencia Lupa",
        "spider": "agencia_lupa",
        "source_url": "https://example.com/1",
        "canonical_url": "https://example.com/1",
        "published_at": "2026-12-01",
        "collected_at": "2026-12-02T00:00:00+00:00",
        "body_full": "Corpo jornalístico protegido " * 20,
        "claim_reviewed_raw": "Claim protegida",
        "author": "Redação",
        "verdict_l2": "falso",
        "cited_urls": [{"youtube_video_id": "dQw4w9WgXcQ"}],
        "media_clues": ["video"],
    }
    (run_dir / "items.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")

    manifest_open = export_frame(
        data_dir=tmp_path,
        version="frame_v2_test",
        tier="open",
    )
    assert manifest_open["total_items"] == 1
    open_dir = tmp_path / "exports" / "frame_v2_test_open"
    exported_line = json.loads((open_dir / "items.jsonl").read_text(encoding="utf-8").strip())
    assert "body_full" not in exported_line
    assert "claim_reviewed_raw" not in exported_line
    assert "author" not in exported_line
    assert exported_line["youtube_video_ids"] == ["dQw4w9WgXcQ"]
    datacard_path = open_dir / "datacard.md"
    assert datacard_path.exists()
    datacard_text = datacard_path.read_text(encoding="utf-8")
    assert "RDP-" not in datacard_text
    assert "ADR-0001" in datacard_text
    assert "ADR-0004" in datacard_text
    assert "docs/COMPLIANCE.md" in datacard_text
    assert (open_dir / "manifest.json").exists()

    with pytest.raises(FileExistsError):
        export_frame(data_dir=tmp_path, version="frame_v2_test", tier="open")
