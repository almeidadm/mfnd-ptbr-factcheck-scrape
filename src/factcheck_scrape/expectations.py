"""Declarative data quality gate (Great Expectations-style) for FactCheckItem v2.0.0."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import yaml

from .schema import FIELD_ENUMS, validate_item

_DEFAULT_SUITE_PATH = Path(__file__).resolve().parents[2] / "configs" / "expectations_v2.yaml"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_HTML_TAG_RE = re.compile(r"</?(?:p|div|span|br|strong|em|a|h[1-6]|li|ul|ol)\b[^>]*>", re.I)
_MOJIBAKE_RE = re.compile(r"(?:Ã£|Ã©|Ã¡|Ã³|Ã§|â€œ|â€|â€“)")
_TRACKING_PARAMS = {"fbclid", "gclid", "igshid", "mc_cid", "mc_eid", "ref"}


@dataclass
class ExpectationResult:
    """Outcome of a single expectation check across a batch of items."""

    name: str
    success: bool
    severity: str
    evaluated_count: int
    unexpected_count: int
    unexpected_percent: float
    details: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the expectation result, truncating ``details`` to 20 entries.

        Returns:
            JSON-serializable dictionary.
        """
        return {
            "name": self.name,
            "success": self.success,
            "severity": self.severity,
            "evaluated_count": self.evaluated_count,
            "unexpected_count": self.unexpected_count,
            "unexpected_percent": round(self.unexpected_percent, 2),
            "details": self.details[:20],
        }


@dataclass
class ValidationReport:
    """Aggregated report across all expectations in an ``ExpectationSuite``."""

    suite_name: str
    total_items: int
    results: list[ExpectationResult]

    @property
    def passed_count(self) -> int:
        """Number of expectations with ``success == True``."""
        return sum(1 for r in self.results if r.success)

    @property
    def failed_count(self) -> int:
        """Number of failed expectations with ``severity == "error"``."""
        return sum(1 for r in self.results if not r.success and r.severity == "error")

    @property
    def warning_count(self) -> int:
        """Number of failed expectations with ``severity == "warning"``."""
        return sum(1 for r in self.results if not r.success and r.severity == "warning")

    @property
    def success(self) -> bool:
        """``True`` when ``failed_count == 0``."""
        return self.failed_count == 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize the full validation report into a dictionary."""
        return {
            "suite_name": self.suite_name,
            "success": self.success,
            "total_items": self.total_items,
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "warning_count": self.warning_count,
            "results": [r.to_dict() for r in self.results],
        }

    def format_text(self) -> str:
        """Render a human-readable summary table of expectation results."""
        status = "PASS" if self.success else "FAIL"
        lines = [
            f"ValidationReport [{self.suite_name}] — {status} "
            f"(items={self.total_items}, passed={self.passed_count}, "
            f"failed={self.failed_count}, warnings={self.warning_count})",
            "-" * 72,
        ]
        for r in self.results:
            mark = "OK" if r.success else r.severity.upper()
            lines.append(
                f"  [{mark:<7}] {r.name:<34} "
                f"unexpected={r.unexpected_count}/{r.evaluated_count} ({r.unexpected_percent:.1f}%)"
            )
            for detail in r.details[:5]:
                lines.append(f"             - {detail}")
        return "\n".join(lines)


class ExpectationSuite:
    """Evaluates 9 deterministic data-quality expectations over ``FactCheckItem`` dicts."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        """Initialize thresholds and required fields from ``config`` (or defaults).

        Args:
            config: Parsed YAML suite dictionary (e.g., from ``configs/expectations_v2.yaml``).
        """
        cfg = config or {}
        self.suite_name = str(cfg.get("suite_name", "mfnd_ptbr_l0_v2"))
        thresholds = cfg.get("thresholds", {})
        self.min_body_full_rate = float(thresholds.get("min_body_full_rate", 0.95))
        self.min_verdict_l2_rate = float(thresholds.get("min_verdict_l2_rate", 0.90))
        self.min_body_char_count = int(thresholds.get("min_body_char_count", 300))
        self.required_not_null = list(
            cfg.get(
                "required_not_null",
                [
                    "item_id",
                    "agency_id",
                    "canonical_url",
                    "title",
                    "published_at",
                    "schema_version",
                    "parser_version",
                    "body_source",
                    "claim_source",
                    "verdict_source_status",
                ],
            )
        )
        raw_overrides = cfg.get("agency_overrides") or {}
        self.agency_overrides: dict[str, dict[str, float | int]] = {}
        for agency, ov in raw_overrides.items():
            if not isinstance(ov, dict):
                continue
            parsed_ov: dict[str, float | int] = {}
            if "min_body_full_rate" in ov:
                parsed_ov["min_body_full_rate"] = float(ov["min_body_full_rate"])
            if "min_verdict_l2_rate" in ov:
                parsed_ov["min_verdict_l2_rate"] = float(ov["min_verdict_l2_rate"])
            if "min_body_char_count" in ov:
                parsed_ov["min_body_char_count"] = int(ov["min_body_char_count"])
            if parsed_ov:
                self.agency_overrides[str(agency)] = parsed_ov

    def get_threshold(self, agency_id: str | None, key: str) -> float | int:
        """Return the effective threshold ``key`` for ``agency_id`` (override or global).

        Args:
            agency_id: Agency identifier (e.g., ``"agencia_lupa"``) or ``None``.
            key: Threshold attribute name (e.g., ``"min_verdict_l2_rate"``).

        Returns:
            Agency-specific override if configured, otherwise the suite default.

        Examples:
            >>> ov = {"e_farsas": {"min_verdict_l2_rate": 0.8}}
            >>> suite = ExpectationSuite({"agency_overrides": ov})
            >>> suite.get_threshold("e_farsas", "min_verdict_l2_rate")
            0.8
            >>> suite.get_threshold("other", "min_verdict_l2_rate")
            0.9
        """
        if agency_id and agency_id in self.agency_overrides:
            ov = self.agency_overrides[agency_id]
            if key in ov:
                return ov[key]
        return getattr(self, key)

    @classmethod
    def from_yaml(cls, path: Path | str) -> ExpectationSuite:
        """Load an ``ExpectationSuite`` from a YAML file.

        Args:
            path: Path to the YAML suite file.

        Returns:
            Configured ``ExpectationSuite`` instance.
        """
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        return cls(data)

    def evaluate(self, items: list[dict[str, Any]]) -> ValidationReport:
        """Run all 9 expectations on ``items`` and return a ``ValidationReport``.

        Args:
            items: List of ``FactCheckItem`` dictionaries.

        Returns:
            ``ValidationReport`` containing per-expectation results.
        """
        results = [
            self._expect_schema_valid(items),
            self._expect_required_fields_not_null(items),
            self._expect_valid_formats(items),
            self._expect_values_in_allowed_sets(items),
            self._expect_unique_identifiers(items),
            self._expect_no_html_or_mojibake(items),
            self._expect_cross_field_consistency(items),
            self._expect_body_completeness(items),
            self._expect_verdict_completeness(items),
        ]
        return ValidationReport(
            suite_name=self.suite_name,
            total_items=len(items),
            results=results,
        )

    @staticmethod
    def _pct(unexpected: int, total: int) -> float:
        return (unexpected / total * 100.0) if total else 0.0

    def _expect_schema_valid(self, items: list[dict[str, Any]]) -> ExpectationResult:
        details: list[str] = []
        for idx, item in enumerate(items):
            try:
                validate_item(item)
            except Exception as exc:
                details.append(f"item[{idx}] ({item.get('item_id', '?')}): {exc}")
        return ExpectationResult(
            name="expect_schema_valid",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=len(details),
            unexpected_percent=self._pct(len(details), len(items)),
            details=details,
        )

    def _expect_required_fields_not_null(self, items: list[dict[str, Any]]) -> ExpectationResult:
        details: list[str] = []
        for idx, item in enumerate(items):
            missing = [f for f in self.required_not_null if item.get(f) in (None, "")]
            if missing:
                details.append(f"item[{idx}]: missing {', '.join(missing)}")
        return ExpectationResult(
            name="expect_required_fields_not_null",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=len(details),
            unexpected_percent=self._pct(len(details), len(items)),
            details=details,
        )

    def _expect_valid_formats(self, items: list[dict[str, Any]]) -> ExpectationResult:
        details: list[str] = []
        for idx, item in enumerate(items):
            errs: list[str] = []
            pub = str(item.get("published_at") or "")
            try:
                datetime.fromisoformat(pub.replace("Z", "+00:00"))
            except ValueError:
                errs.append(f"invalid published_at={pub!r}")

            canon = str(item.get("canonical_url") or "")
            parsed = urlsplit(canon)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                errs.append(f"invalid canonical_url={canon!r}")
            else:
                qkeys = {k.lower() for k, _ in parse_qsl(parsed.query)}
                if any(k.startswith("utm_") or k in _TRACKING_PARAMS for k in qkeys):
                    errs.append("tracking params in canonical_url")

            raw_sha = item.get("raw_sha256")
            if raw_sha is not None and not _SHA256_RE.match(str(raw_sha)):
                errs.append("invalid raw_sha256")

            if errs:
                details.append(f"item[{idx}]: {'; '.join(errs)}")
        return ExpectationResult(
            name="expect_valid_formats",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=len(details),
            unexpected_percent=self._pct(len(details), len(items)),
            details=details,
        )

    def _expect_values_in_allowed_sets(self, items: list[dict[str, Any]]) -> ExpectationResult:
        details: list[str] = []
        for idx, item in enumerate(items):
            for field_name, allowed in FIELD_ENUMS.items():
                if field_name in item and item[field_name] not in allowed:
                    details.append(
                        f"item[{idx}].{field_name}={item[field_name]!r} not in {allowed}"
                    )
        return ExpectationResult(
            name="expect_values_in_allowed_sets",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=len(details),
            unexpected_percent=self._pct(len(details), len(items)),
            details=details,
        )

    def _expect_unique_identifiers(self, items: list[dict[str, Any]]) -> ExpectationResult:
        seen_ids: set[str] = set()
        seen_urls: set[str] = set()
        details: list[str] = []
        for idx, item in enumerate(items):
            iid = str(item.get("item_id") or "")
            curl = str(item.get("canonical_url") or "")
            if iid in seen_ids or curl in seen_urls:
                details.append(f"item[{idx}] duplicate id/url: {iid}")
            seen_ids.add(iid)
            seen_urls.add(curl)
        return ExpectationResult(
            name="expect_unique_identifiers",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=len(details),
            unexpected_percent=self._pct(len(details), len(items)),
            details=details,
        )

    def _expect_no_html_or_mojibake(self, items: list[dict[str, Any]]) -> ExpectationResult:
        details: list[str] = []
        for idx, item in enumerate(items):
            for fname in ("title", "summary", "body_full"):
                val = item.get(fname)
                if not isinstance(val, str) or not val:
                    continue
                if _HTML_TAG_RE.search(val) or "&nbsp;" in val or _MOJIBAKE_RE.search(val):
                    details.append(f"item[{idx}].{fname} has HTML/mojibake residue")
                    break
        return ExpectationResult(
            name="expect_no_html_or_mojibake",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=len(details),
            unexpected_percent=self._pct(len(details), len(items)),
            details=details,
        )

    def _expect_cross_field_consistency(self, items: list[dict[str, Any]]) -> ExpectationResult:
        details: list[str] = []
        for idx, item in enumerate(items):
            body_full = item.get("body_full")
            body_source = item.get("body_source")
            body_chars = item.get("body_char_count")
            if (body_full is None) != (body_source == "none"):
                details.append(f"item[{idx}]: body_full/body_source mismatch")
            elif body_chars != len(body_full or ""):
                details.append(f"item[{idx}]: body_char_count mismatch")

            if item.get("claim_reviewed_raw") and item.get("claim_source") == "missing":
                details.append(f"item[{idx}]: claim_reviewed_raw present with claim_source=missing")

            if (
                item.get("verdict_source_status") == "missing"
                and item.get("verdict_l2") is not None
            ):
                details.append(f"item[{idx}]: verdict_l2 set when verdict_source_status=missing")

        return ExpectationResult(
            name="expect_cross_field_consistency",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=len(details),
            unexpected_percent=self._pct(len(details), len(items)),
            details=details,
        )

    def _expect_body_completeness(self, items: list[dict[str, Any]]) -> ExpectationResult:
        if not items:
            return ExpectationResult(
                name="expect_body_completeness",
                success=True,
                severity="error",
                evaluated_count=0,
                unexpected_count=0,
                unexpected_percent=0.0,
                details=[],
            )
        if not self.agency_overrides:
            short = sum(
                1
                for item in items
                if int(item.get("body_char_count") or 0) < self.min_body_char_count
            )
            rate = 1.0 - (short / len(items))
            ok = rate >= self.min_body_full_rate
            details = (
                [] if ok else [f"body_full_rate={rate:.2%} < {self.min_body_full_rate:.0%}"]
            )
            return ExpectationResult(
                name="expect_body_completeness",
                success=ok,
                severity="error",
                evaluated_count=len(items),
                unexpected_count=short,
                unexpected_percent=self._pct(short, len(items)),
                details=details,
            )

        by_agency: dict[str, list[dict[str, Any]]] = {}
        for item in items:
            key = str(item.get("agency_id") or item.get("spider") or "unknown")
            by_agency.setdefault(key, []).append(item)

        short_total = 0
        details: list[str] = []
        for agency_key in sorted(by_agency):
            group = by_agency[agency_key]
            min_chars = int(self.get_threshold(agency_key, "min_body_char_count"))
            min_rate = float(self.get_threshold(agency_key, "min_body_full_rate"))
            short = sum(1 for it in group if int(it.get("body_char_count") or 0) < min_chars)
            short_total += short
            rate = 1.0 - (short / len(group))
            if rate < min_rate:
                details.append(f"{agency_key}: body_full_rate={rate:.2%} < {min_rate:.0%}")

        return ExpectationResult(
            name="expect_body_completeness",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=short_total,
            unexpected_percent=self._pct(short_total, len(items)),
            details=details,
        )

    def _expect_verdict_completeness(self, items: list[dict[str, Any]]) -> ExpectationResult:
        if not items:
            return ExpectationResult(
                name="expect_verdict_completeness",
                success=True,
                severity="error",
                evaluated_count=0,
                unexpected_count=0,
                unexpected_percent=0.0,
                details=[],
            )
        if not self.agency_overrides:
            missing = sum(1 for item in items if not item.get("verdict_l2"))
            rate = 1.0 - (missing / len(items))
            ok = rate >= self.min_verdict_l2_rate
            details = (
                [] if ok else [f"verdict_l2_rate={rate:.2%} < {self.min_verdict_l2_rate:.0%}"]
            )
            return ExpectationResult(
                name="expect_verdict_completeness",
                success=ok,
                severity="error",
                evaluated_count=len(items),
                unexpected_count=missing,
                unexpected_percent=self._pct(missing, len(items)),
                details=details,
            )

        by_agency: dict[str, list[dict[str, Any]]] = {}
        for item in items:
            key = str(item.get("agency_id") or item.get("spider") or "unknown")
            by_agency.setdefault(key, []).append(item)

        missing_total = 0
        details: list[str] = []
        for agency_key in sorted(by_agency):
            group = by_agency[agency_key]
            min_rate = float(self.get_threshold(agency_key, "min_verdict_l2_rate"))
            missing = sum(1 for it in group if not it.get("verdict_l2"))
            missing_total += missing
            rate = 1.0 - (missing / len(group))
            if rate < min_rate:
                details.append(f"{agency_key}: verdict_l2_rate={rate:.2%} < {min_rate:.0%}")

        return ExpectationResult(
            name="expect_verdict_completeness",
            success=len(details) == 0,
            severity="error",
            evaluated_count=len(items),
            unexpected_count=missing_total,
            unexpected_percent=self._pct(missing_total, len(items)),
            details=details,
        )


def validate_items(
    items: list[dict[str, Any]],
    *,
    suite_path: Path | str | None = None,
) -> ValidationReport:
    """Evaluate ``ExpectationSuite`` (from ``suite_path`` or default YAML) on ``items``.

    Args:
        items: List of ``FactCheckItem`` dictionaries.
        suite_path: Optional YAML suite path (defaults to ``configs/expectations_v2.yaml``).

    Returns:
        ``ValidationReport``.
    """
    path = Path(suite_path) if suite_path else _DEFAULT_SUITE_PATH
    suite = ExpectationSuite.from_yaml(path) if path.exists() else ExpectationSuite()
    return suite.evaluate(items)


def validate_run(
    run_dir: Path,
    *,
    suite_path: Path | str | None = None,
) -> ValidationReport:
    """Load ``<run_dir>/items.jsonl`` (skipping malformed lines) and validate it.

    Args:
        run_dir: Run directory containing ``items.jsonl``.
        suite_path: Optional YAML suite path.

    Returns:
        ``ValidationReport``.
    """
    items_path = Path(run_dir) / "items.jsonl"
    items: list[dict[str, Any]] = []
    if items_path.exists():
        for line in items_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return validate_items(items, suite_path=suite_path)
