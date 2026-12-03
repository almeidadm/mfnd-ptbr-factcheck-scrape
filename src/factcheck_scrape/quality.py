"""Quality metrics per spider — analyzes items from a run's items.jsonl."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from .schema import OPTIONAL_FIELDS

QUALITY_TEXT_FIELDS = {"claim", "summary", "body", "verdict", "author"}


@dataclass
class SpiderQuality:
    """Aggregated quality and provenance metrics for a single spider."""

    spider: str
    total_items: int = 0
    optional_fill: Dict[str, int] = field(default_factory=dict)
    verdict_null_count: int = 0
    verdict_filled_count: int = 0
    summary_lengths: List[int] = field(default_factory=list)
    claim_lengths: List[int] = field(default_factory=list)
    body_lengths: List[int] = field(default_factory=list)
    body_full_300_count: int = 0
    verdict_l2_filled_count: int = 0
    claim_title_dup_count: int = 0
    cited_urls_filled_count: int = 0
    youtube_links_count: int = 0
    verdict_l2_counts: Dict[str, int] = field(default_factory=dict)

    @property
    def optional_fill_rates(self) -> Dict[str, float]:
        """Per-optional-field fill rate rounded to 4 decimals."""
        if self.total_items == 0:
            return {}
        return {
            k: round(v / self.total_items, 4)
            for k, v in sorted(self.optional_fill.items())
        }

    @property
    def verdict_fill_rate(self) -> float:
        """Fraction of items with non-empty ``verdict``."""
        if self.total_items == 0:
            return 0.0
        return round(self.verdict_filled_count / self.total_items, 4)

    @property
    def avg_summary_length(self) -> float:
        """Mean stripped character length of non-empty ``summary`` values."""
        if not self.summary_lengths:
            return 0.0
        return round(sum(self.summary_lengths) / len(self.summary_lengths), 1)

    @property
    def avg_claim_length(self) -> float:
        """Mean stripped character length of non-empty ``claim`` values."""
        if not self.claim_lengths:
            return 0.0
        return round(sum(self.claim_lengths) / len(self.claim_lengths), 1)

    @property
    def avg_body_length(self) -> float:
        """Mean stripped character length of non-empty ``body_full``/``body`` values."""
        if not self.body_lengths:
            return 0.0
        return round(sum(self.body_lengths) / len(self.body_lengths), 1)

    @property
    def body_full_rate(self) -> float:
        """Fraction of items with ``len(body_full or body) >= 300``."""
        if self.total_items == 0:
            return 0.0
        return round(self.body_full_300_count / self.total_items, 4)

    @property
    def verdict_l2_fill_rate(self) -> float:
        """Fraction of items with non-empty ``verdict_l2``."""
        if self.total_items == 0:
            return 0.0
        return round(self.verdict_l2_filled_count / self.total_items, 4)

    @property
    def claim_title_dup_rate(self) -> float:
        """Fraction of items with ``claim_is_title_duplicate == True``."""
        if self.total_items == 0:
            return 0.0
        return round(self.claim_title_dup_count / self.total_items, 4)

    @property
    def cited_urls_rate(self) -> float:
        """Fraction of items with at least one entry in ``cited_urls``."""
        if self.total_items == 0:
            return 0.0
        return round(self.cited_urls_filled_count / self.total_items, 4)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize all computed quality metrics into a dictionary."""
        return {
            "spider": self.spider,
            "total_items": self.total_items,
            "optional_fill_rates": self.optional_fill_rates,
            "verdict_fill_rate": self.verdict_fill_rate,
            "verdict_l2_fill_rate": self.verdict_l2_fill_rate,
            "body_full_rate": self.body_full_rate,
            "claim_title_dup_rate": self.claim_title_dup_rate,
            "cited_urls_rate": self.cited_urls_rate,
            "youtube_links_count": self.youtube_links_count,
            "verdict_l2_counts": dict(sorted(self.verdict_l2_counts.items())),
            "avg_summary_length": self.avg_summary_length,
            "avg_claim_length": self.avg_claim_length,
            "avg_body_length": self.avg_body_length,
        }


def _is_filled(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str) and not value.strip():
        return False
    if isinstance(value, list) and len(value) == 0:
        return False
    return True


def analyze_items(items: list[dict[str, Any]]) -> Dict[str, SpiderQuality]:
    """Compute per-spider ``SpiderQuality`` metrics across ``items``.

    Args:
        items: List of ``FactCheckItem`` dictionaries.

    Returns:
        Dictionary mapping spider name to ``SpiderQuality``.

    Examples:
        >>> q = analyze_items([{"spider": "s1", "body_full": "x" * 300, "verdict_l2": "falso"}])
        >>> (q["s1"].body_full_rate, q["s1"].verdict_l2_fill_rate)
        (1.0, 1.0)
    """
    by_spider: Dict[str, SpiderQuality] = {}

    for item in items:
        spider = item.get("spider", "unknown")
        if spider not in by_spider:
            by_spider[spider] = SpiderQuality(spider=spider)
        sq = by_spider[spider]
        sq.total_items += 1

        for opt_field in OPTIONAL_FIELDS:
            if _is_filled(item.get(opt_field)):
                sq.optional_fill[opt_field] = sq.optional_fill.get(opt_field, 0) + 1

        if _is_filled(item.get("verdict")):
            sq.verdict_filled_count += 1
        else:
            sq.verdict_null_count += 1

        summary = item.get("summary")
        if isinstance(summary, str) and summary.strip():
            sq.summary_lengths.append(len(summary.strip()))

        claim = item.get("claim")
        if isinstance(claim, str) and claim.strip():
            sq.claim_lengths.append(len(claim.strip()))

        body = item.get("body_full") or item.get("body")
        if isinstance(body, str) and body.strip():
            body_len = len(body.strip())
            sq.body_lengths.append(body_len)
            if body_len >= 300:
                sq.body_full_300_count += 1

        verdict_l2 = item.get("verdict_l2")
        if isinstance(verdict_l2, str) and verdict_l2.strip():
            sq.verdict_l2_filled_count += 1
            sq.verdict_l2_counts[verdict_l2] = sq.verdict_l2_counts.get(verdict_l2, 0) + 1

        if item.get("claim_is_title_duplicate"):
            sq.claim_title_dup_count += 1

        cited = item.get("cited_urls")
        if isinstance(cited, list) and len(cited) > 0:
            sq.cited_urls_filled_count += 1
            sq.youtube_links_count += sum(
                1 for entry in cited if isinstance(entry, dict) and entry.get("youtube_video_id")
            )

    return by_spider


def evaluate_slas(
    quality: Dict[str, SpiderQuality],
    *,
    min_body_full_rate: float = 0.95,
    min_verdict_l2_rate: float = 0.90,
) -> list[str]:
    """Return list of SLA violation messages across spiders (skipping zero-item spiders).

    Args:
        quality: Mapping of spider name to ``SpiderQuality``.
        min_body_full_rate: Minimum required ``body_full_rate``.
        min_verdict_l2_rate: Minimum required ``verdict_l2_fill_rate``.

    Returns:
        Sorted list of human-readable SLA violation strings.

    Examples:
        >>> evaluate_slas({"s1": SpiderQuality(spider="s1", total_items=0)})
        []
    """
    violations: list[str] = []
    for name in sorted(quality):
        sq = quality[name]
        if sq.total_items == 0:
            continue
        if sq.body_full_rate < min_body_full_rate:
            violations.append(
                f"{name}: body_full_rate={sq.body_full_rate:.2%} < {min_body_full_rate:.0%}"
            )
        if sq.verdict_l2_fill_rate < min_verdict_l2_rate:
            violations.append(
                f"{name}: verdict_l2_fill_rate={sq.verdict_l2_fill_rate:.2%} "
                f"< {min_verdict_l2_rate:.0%}"
            )
    return violations


def analyze_run(run_dir: Path) -> Dict[str, SpiderQuality]:
    """Load ``<run_dir>/items.jsonl`` (skipping malformed lines) and return ``analyze_items()``.

    Args:
        run_dir: Run directory containing ``items.jsonl``.

    Returns:
        Dictionary mapping spider name to ``SpiderQuality`` (``{}`` if file missing).
    """
    items_path = run_dir / "items.jsonl"
    if not items_path.exists():
        return {}
    items = []
    for line in items_path.read_text(encoding="utf-8").strip().split("\n"):
        line = line.strip()
        if line:
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return analyze_items(items)


def format_quality_text(quality: Dict[str, SpiderQuality]) -> str:
    """Render a human-readable ASCII table of ``SpiderQuality`` metrics.

    Args:
        quality: Mapping of spider name to ``SpiderQuality``.

    Returns:
        Formatted multi-line report string.
    """
    if not quality:
        return "No items to analyze."

    lines: list[str] = []
    lines.append(
        f"{'Spider':<25} {'Items':>6} {'Verdict':>8} "
        f"{'AvgSumm':>8} {'AvgClaim':>9} {'AvgBody':>8}"
    )
    lines.append("-" * 70)

    for name in sorted(quality):
        sq = quality[name]
        lines.append(
            f"{sq.spider:<25} {sq.total_items:>6} {sq.verdict_fill_rate:>7.0%}"
            f" {sq.avg_summary_length:>8.0f} {sq.avg_claim_length:>9.0f} {sq.avg_body_length:>8.0f}"
        )

    lines.append("")
    lines.append("Optional field fill rates:")
    all_fields = sorted(OPTIONAL_FIELDS)
    header = f"  {'Spider':<25}" + "".join(f" {f[:6]:>7}" for f in all_fields)
    lines.append(header)
    lines.append("  " + "-" * (25 + 7 * len(all_fields)))

    for name in sorted(quality):
        sq = quality[name]
        rates = sq.optional_fill_rates
        row = f"  {sq.spider:<25}"
        for f in all_fields:
            rate = rates.get(f, 0.0)
            row += f" {rate:>6.0%}"
        lines.append(row)

    return "\n".join(lines)
