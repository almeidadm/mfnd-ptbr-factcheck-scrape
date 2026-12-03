"""Single source of truth for ``FactCheckItem`` (v2.0.0), JSON Schema, and validation."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Union, get_args, get_origin, get_type_hints
from urllib.parse import urlsplit

from .utils import canonicalize_url

PLACEHOLDER_PUBLISHED_AT_VALUES = frozenset({"-", "\u2013", "\u2014"})

URI_FIELDS = frozenset({"source_url", "canonical_url"})
SCHEMA_VERSION = "2.0.0"

FIELD_ENUMS: dict[str, list[Any]] = {
    "body_source": ["jsonld_articleBody", "html_container", "summary_fallback", "none", None],
    "claim_source": ["claimreview_jsonld", "html_claim_box", "title_explicit", "missing", None],
    "verdict_l2": ["verdadeiro", "enganoso_misto", "falso", "nei", None],
    "verdict_source_status": [
        "claimreview_jsonld",
        "html_badge",
        "inferred_heuristic",
        "missing",
        None,
    ],
}


@dataclass
class FactCheckItem:
    """Canonical Layer-L0 fact-check record (``schema_version = "2.0.0"``).

    Fields without defaults form ``REQUIRED_FIELDS``; fields with defaults form
    ``OPTIONAL_FIELDS``. Both sets are derived dynamically from dataclass introspection.
    """

    item_id: str
    agency_id: str
    agency_name: str
    spider: str
    source_url: str
    canonical_url: str
    title: str
    published_at: str
    collected_at: str
    run_id: str
    claim: Optional[str] = None
    summary: Optional[str] = None
    verdict: Optional[str] = None
    rating: Optional[str] = None
    author: Optional[str] = None
    body: Optional[str] = None
    language: Optional[str] = None
    country: Optional[str] = None
    topics: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    source_type: Optional[str] = None
    # v2.0.0 fields (L0 provenance, 4-level L2 verdict, multimodal signals)
    schema_version: str = SCHEMA_VERSION
    updated_at: Optional[str] = None
    raw_sha256: Optional[str] = None
    parser_version: Optional[str] = None
    git_commit: Optional[str] = None
    body_full: Optional[str] = None
    body_source: Optional[str] = None
    body_char_count: int = 0
    claim_reviewed_raw: Optional[str] = None
    claim_source: Optional[str] = None
    claim_is_title_duplicate: bool = False
    spider_claim_policy: Optional[str] = None
    rating_raw: Optional[str] = None
    rating_scale_raw: Optional[str] = None
    verdict_l2: Optional[str] = None
    verdict_source_status: Optional[str] = None
    verdict_mapping_version: Optional[str] = None
    cited_urls: list[dict[str, Any]] = field(default_factory=list)
    media_clues: list[str] = field(default_factory=list)
    agency_license_tier: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize all dataclass fields into a plain dictionary.

        Returns:
            Dictionary mapping every ``FactCheckItem`` field name to its value.
        """
        return {f.name: getattr(self, f.name) for f in fields(self)}


def _derive_field_sets() -> tuple[frozenset[str], frozenset[str]]:
    required = set()
    optional = set()
    for f in fields(FactCheckItem):
        has_default = (
            f.default is not dataclasses.MISSING
            or f.default_factory is not dataclasses.MISSING
        )
        if has_default:
            optional.add(f.name)
        else:
            required.add(f.name)
    return frozenset(required), frozenset(optional)


REQUIRED_FIELDS, OPTIONAL_FIELDS = _derive_field_sets()


def _python_type_to_json_schema(name: str, resolved_type: Any) -> dict[str, Any]:
    origin = get_origin(resolved_type)
    args = get_args(resolved_type)

    if name == "cited_urls":
        return {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "canonical_url": {"type": "string"},
                    "platform": {"type": "string"},
                    "youtube_video_id": {"type": ["string", "null"]},
                    "link_origin": {"type": "string"},
                },
                "required": ["url", "canonical_url", "platform", "link_origin"],
                "additionalProperties": True,
            },
        }

    if origin is list:
        return {"type": "array", "items": {"type": "string"}}

    if resolved_type is bool:
        return {"type": "boolean"}

    if resolved_type is int:
        return {"type": "integer", "minimum": 0}

    is_optional = origin is Union and type(None) in args
    if is_optional:
        schema: dict[str, Any] = {"type": ["string", "null"]}
    else:
        schema = {"type": "string"}

    if name in URI_FIELDS:
        schema["format"] = "uri"
    if name in FIELD_ENUMS:
        schema["enum"] = FIELD_ENUMS[name]

    return schema


def generate_json_schema() -> dict[str, Any]:
    """Generate the JSON Schema Draft 2020-12 definition from ``FactCheckItem``.

    Returns:
        JSON Schema dictionary with ``additionalProperties: False`` and sorted ``required``.
    """
    hints = get_type_hints(FactCheckItem)
    properties = {}
    required = []
    for f in fields(FactCheckItem):
        properties[f.name] = _python_type_to_json_schema(f.name, hints[f.name])
        if f.name in REQUIRED_FIELDS:
            required.append(f.name)

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "FactCheckItem",
        "type": "object",
        "required": sorted(required),
        "properties": properties,
        "additionalProperties": False,
    }


def write_json_schema(path: Path | str = "docs/schema.json") -> None:
    """Write the generated JSON Schema to ``path``, creating parent directories if needed.

    Args:
        path: Output file path (default: ``"docs/schema.json"``).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    schema = generate_json_schema()
    path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


_CACHED_SCHEMA: dict[str, Any] | None = None
_CACHED_VALIDATOR: Any = None


def _get_validator():
    global _CACHED_SCHEMA, _CACHED_VALIDATOR
    if _CACHED_VALIDATOR is None:
        from jsonschema import Draft202012Validator

        _CACHED_SCHEMA = generate_json_schema()
        Draft202012Validator.check_schema(_CACHED_SCHEMA)
        _CACHED_VALIDATOR = Draft202012Validator(_CACHED_SCHEMA)
    return _CACHED_VALIDATOR


def validate_item(item: Dict[str, Any]) -> None:
    """Validate an item dictionary against JSON Schema Draft 2020-12 and quality invariants.

    Enforces schema conformance, non-empty values for all ``REQUIRED_FIELDS``,
    ``title`` not matching ``source_url``/``canonical_url``, and ``published_at`` not
    being a placeholder dash.

    Args:
        item: Normalized item dictionary.

    Raises:
        ValueError: If schema validation, required non-empty check, or quality check fails.
    """
    validator = _get_validator()
    errors = sorted(validator.iter_errors(item), key=lambda e: list(e.path))
    if errors:
        messages = []
        for err in errors:
            path = ".".join(str(p) for p in err.absolute_path) if err.absolute_path else "(root)"
            messages.append(f"{path}: {err.message}")
        raise ValueError("; ".join(messages))

    # Required fields must be non-empty strings (jsonschema only checks presence)
    missing = [f for f in REQUIRED_FIELDS if not item.get(f)]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(sorted(missing))}")

    _validate_item_quality(item)


def normalize_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """Filter unknown keys and fill v2.0.0 defaults on an item dictionary.

    Keeps only keys in ``REQUIRED_FIELDS | OPTIONAL_FIELDS``, coerces ``None`` list
    fields to ``[]``, sets default ``schema_version = "2.0.0"``, and computes
    ``body_char_count`` and ``claim_is_title_duplicate`` when ``None``.

    Args:
        item: Raw item dictionary.

    Returns:
        New normalized dictionary ready for ``validate_item()``.

    Examples:
        >>> out = normalize_item({"title": "T", "topics": None, "extra": 1})
        >>> ("extra" in out, out["topics"], out["schema_version"])
        (False, [], '2.0.0')
    """
    normalized = {
        key: value for key, value in item.items() if key in REQUIRED_FIELDS | OPTIONAL_FIELDS
    }
    for key in ("topics", "tags", "entities", "cited_urls", "media_clues"):
        if key in normalized and normalized[key] is None:
            normalized[key] = []
    normalized.setdefault("schema_version", SCHEMA_VERSION)
    if normalized.get("body_char_count") is None:
        body_text = normalized.get("body_full") or normalized.get("body") or ""
        normalized["body_char_count"] = len(str(body_text))
    if normalized.get("claim_is_title_duplicate") is None:
        normalized["claim_is_title_duplicate"] = False
    return normalized


def as_item_dict(item: Any) -> Dict[str, Any]:
    """Convert a ``FactCheckItem`` or ``Mapping`` to a plain ``dict``.

    Args:
        item: ``FactCheckItem`` instance or mapping.

    Returns:
        Plain dictionary copy.

    Raises:
        TypeError: If ``item`` is neither ``FactCheckItem`` nor ``Mapping``.

    Examples:
        >>> as_item_dict({"a": 1})
        {'a': 1}
    """
    if isinstance(item, FactCheckItem):
        return item.to_dict()
    if isinstance(item, Mapping):
        return dict(item)
    raise TypeError("Item must be dict or FactCheckItem")


def required_fields() -> Iterable[str]:
    """Return sorted required field names of ``FactCheckItem``.

    Returns:
        Sorted list of required field names.
    """
    return sorted(REQUIRED_FIELDS)


def optional_fields() -> Iterable[str]:
    """Return sorted optional field names of ``FactCheckItem``.

    Returns:
        Sorted list of optional field names.
    """
    return sorted(OPTIONAL_FIELDS)


def _validate_item_quality(item: Dict[str, Any]) -> None:
    title = str(item.get("title", "")).strip()
    published_at = str(item.get("published_at", "")).strip()

    if title and _is_probable_url(title):
        candidates = {
            canonicalize_url(str(item.get("source_url", "")).strip()),
            canonicalize_url(str(item.get("canonical_url", "")).strip()),
        }
        if canonicalize_url(title) in candidates:
            raise ValueError("Invalid title: matches item URL")

    if published_at in PLACEHOLDER_PUBLISHED_AT_VALUES:
        raise ValueError("Invalid published_at: placeholder value")


def _is_probable_url(value: str) -> bool:
    if not value:
        return False
    parsed = urlsplit(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
