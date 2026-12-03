"""Base spider class providing v2.0.0 provenance, archiving, and item building."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Optional

import scrapy

from ..logging import get_logger
from ..multimodal import extract_cited_urls, extract_media_clues
from ..raw_archive import RawArchive
from ..schema import SCHEMA_VERSION
from ..utils import (
    PARSER_VERSION,
    canonicalize_url,
    compute_sha256_bytes,
    get_git_commit,
    make_item_id,
    utc_now_iso,
)
from ..verdict_map import VERDICT_MAPPING_VERSION, map_rating_to_verdict_l2
from .helpers import claimreview as _cr
from .helpers import jsonld as _jl
from .helpers import taxonomy as _tx
from .helpers import text as _txt


class BaseFactCheckSpider(scrapy.Spider):
    """Base Scrapy spider for all fact-checking agencies.

    Subclasses should define ``name``, ``agency_id``, ``agency_name``,
    ``allowed_domains``, ``spider_claim_policy``, ``body_selectors``, and ``enabled``.
    """

    agency_id: str = ""
    agency_name: str = ""
    start_urls: list[str] = []
    allowed_domains: list[str] = []
    spider_claim_policy: str = "claimreview_or_none"
    body_selectors: tuple[str, ...] = ()
    agency_license_tier: str = "restricted_2a"
    # Spiders desativados continuam no repositorio (contrato/historico), mas
    # ficam fora de list_spiders() e de `run --spider all`.
    enabled: bool = True

    def __init__(self, *args, **kwargs):
        """Initialize the Scrapy spider and bind a structured logger."""
        super().__init__(*args, **kwargs)
        self.logger_struct = get_logger(self.name)

    # -- text helpers (delegate to helpers.text) --

    def canonicalize(self, url: str) -> str:
        """Normalize ``url`` using ``utils.canonicalize_url()``."""
        return canonicalize_url(url)

    def clean_text(self, value: Any) -> str | None:
        """Delegate to ``helpers.text.clean_text()``."""
        return _txt.clean_text(value)

    def first_text(self, *values: Any) -> str | None:
        """Delegate to ``helpers.text.first_text()``."""
        return _txt.first_text(*values)

    def is_probable_url(self, value: Any) -> bool:
        """Delegate to ``helpers.text.is_probable_url()``."""
        return _txt.is_probable_url(value)

    def is_placeholder_published_at(self, value: Any) -> bool:
        """Delegate to ``helpers.text.is_placeholder_published_at()``."""
        return _txt.is_placeholder_published_at(value)

    def listify(self, value: Any) -> list[Any]:
        """Delegate to ``helpers.text.listify()``."""
        return _txt.listify(value)

    def split_keywords(self, value: Any) -> list[str]:
        """Delegate to ``helpers.text.split_keywords()``."""
        return _txt.split_keywords(value)

    def extract_names(self, value: Any) -> list[str]:
        """Delegate to ``helpers.text.extract_names()``."""
        return _txt.extract_names(value)

    def unique_list(self, values: Iterable[str]) -> list[str]:
        """Delegate to ``helpers.text.unique_list()``."""
        return _txt.unique_list(values)

    def extract_label_prefix_before_colon(self, value: Any) -> str | None:
        """Delegate to ``helpers.text.extract_label_prefix_before_colon()``."""
        return _txt.extract_label_prefix_before_colon(value)

    def extract_text_after_colon(self, value: Any) -> str | None:
        """Delegate to ``helpers.text.extract_text_after_colon()``."""
        return _txt.extract_text_after_colon(value)

    def meta_first(self, response, *selectors: str) -> str | None:
        """Delegate to ``helpers.text.meta_first()``."""
        return _txt.meta_first(response, *selectors)

    # -- validation --

    def validate_extracted_article(
        self,
        response,
        *,
        title: Any,
        published_at: Any,
        source_url: str | None = None,
        canonical_url: str | None = None,
    ) -> bool:
        """Validate minimum article invariants (non-empty ``title`` != URL, valid ``published_at``).

        Logs ``dropping_invalid_article`` with reasons when returning ``False``.

        Args:
            response: Scrapy ``Response``.
            title: Extracted article title.
            published_at: Extracted publication timestamp.
            source_url: Optional source URL override.
            canonical_url: Optional canonical URL override.

        Returns:
            ``True`` if valid, ``False`` otherwise.
        """
        cleaned_title = self.clean_text(title)
        cleaned_published_at = self.clean_text(published_at)
        source_candidate = source_url or response.url
        canonical_candidate = canonical_url or source_candidate
        invalid_reasons: list[str] = []

        if not cleaned_title:
            invalid_reasons.append("missing_title")
        elif self.is_probable_url(cleaned_title):
            title_candidate = self.canonicalize(cleaned_title)
            url_candidates = {
                self.canonicalize(response.url),
                self.canonicalize(source_candidate),
                self.canonicalize(canonical_candidate),
            }
            if title_candidate in url_candidates:
                invalid_reasons.append("title_matches_url")

        if not cleaned_published_at:
            invalid_reasons.append("missing_published_at")
        elif self.is_placeholder_published_at(cleaned_published_at):
            invalid_reasons.append("placeholder_published_at")

        if invalid_reasons:
            self.logger_struct.warning(
                "dropping_invalid_article",
                url=response.url,
                canonical_url=canonical_candidate,
                invalid_reasons=invalid_reasons,
            )
            return False

        return True

    # -- JSON-LD (delegate to helpers.jsonld) --

    def extract_jsonld(self, response) -> list[dict[str, Any]]:
        """Delegate to ``helpers.jsonld.extract_jsonld()``."""
        return _jl.extract_jsonld(response, logger=self.logger_struct)

    def jsonld_type_matches(self, item: dict[str, Any], expected: str) -> bool:
        """Delegate to ``helpers.jsonld.jsonld_type_matches()``."""
        return _jl.jsonld_type_matches(item, expected)

    def pick_jsonld(self, items: Iterable[dict[str, Any]], *expected_types: str) -> dict[str, Any]:
        """Delegate to ``helpers.jsonld.pick_jsonld()``."""
        return _jl.pick_jsonld(items, *expected_types)

    # -- ClaimReview (delegate to helpers.claimreview) --

    def extract_verdict_and_rating(
        self, claim_review: dict[str, Any]
    ) -> tuple[str | None, str | None]:
        """Delegate to ``helpers.claimreview.extract_verdict_and_rating()``."""
        return _cr.extract_verdict_and_rating(claim_review)

    def extract_canonical_url(self, response, *items: dict[str, Any]) -> str:
        """Delegate to ``helpers.claimreview.extract_canonical_url()``."""
        return _cr.extract_canonical_url(response, *items, canonicalize_fn=self.canonicalize)

    def extract_author(self, response, *items: dict[str, Any]) -> str | None:
        """Delegate to ``helpers.claimreview.extract_author()``."""
        return _cr.extract_author(response, *items)

    def extract_body(self, response, *items: dict[str, Any]) -> str | None:
        """Delegate to ``helpers.claimreview.extract_body()``."""
        return _cr.extract_body(response, *items, container_selectors=self.body_selectors)

    def extract_body_with_source(
        self, response, *items: dict[str, Any]
    ) -> tuple[str | None, str]:
        """Delegate to ``helpers.claimreview.extract_body_with_source()``."""
        return _cr.extract_body_with_source(
            response, *items, container_selectors=self.body_selectors
        )

    def extract_updated_at(self, response, *items: dict[str, Any]) -> str | None:
        """Extract last-modified timestamp from JSON-LD ``dateModified`` or HTML meta tags."""
        for item in items:
            if isinstance(item, dict):
                val = self.clean_text(item.get("dateModified"))
                if val:
                    return val
        return self.meta_first(
            response,
            "meta[property='article:modified_time']::attr(content)",
            "meta[itemprop='dateModified']::attr(content)",
        )

    def extract_claim_with_source(
        self,
        claim_review: dict[str, Any],
        article: dict[str, Any] | None = None,
        *,
        explicit_claim: str | None = None,
        explicit_source: str | None = None,
    ) -> tuple[str | None, str]:
        """Extract ``(claim_reviewed_raw, claim_source)`` without silent ``title`` fallback.

        Checks ``claim_review["claimReviewed"]``, then ``article["claimReviewed"]``, then
        ``explicit_claim`` (when ``explicit_source`` is given), otherwise returns
        ``(None, "missing")``.
        """
        cr_claim = self.clean_text(claim_review.get("claimReviewed"))
        if cr_claim:
            return cr_claim, "claimreview_jsonld"
        if article:
            art_claim = self.clean_text(article.get("claimReviewed"))
            if art_claim:
                return art_claim, "claimreview_jsonld"
        if explicit_claim and explicit_source:
            cleaned = self.clean_text(explicit_claim)
            if cleaned:
                return cleaned, explicit_source
        return None, "missing"

    def extract_verdict_with_provenance(
        self,
        claim_review: dict[str, Any],
        *,
        badge_text: str | None = None,
        heuristic_sources: tuple[Any, ...] = (),
    ) -> tuple[str | None, str | None, str | None, str | None, str]:
        """Extract verdict, rating, scale, ``verdict_l2``, and ``verdict_source_status``.

        Priority: ``claimreview_jsonld`` > ``html_badge`` > ``inferred_heuristic`` > ``missing``.

        Returns:
            5-tuple ``(verdict, rating_raw, rating_scale_raw, verdict_l2, status)``.
        """
        cr_verdict, cr_rating = self.extract_verdict_and_rating(claim_review)
        rating_scale_raw = None
        review_rating = claim_review.get("reviewRating")
        if isinstance(review_rating, dict):
            best = self.clean_text(review_rating.get("bestRating"))
            worst = self.clean_text(review_rating.get("worstRating"))
            if best or worst:
                rating_scale_raw = f"{worst or '?'}..{best or '?'}"

        if cr_verdict:
            verdict_l2 = map_rating_to_verdict_l2(cr_verdict)
            return cr_verdict, cr_verdict, rating_scale_raw, verdict_l2, "claimreview_jsonld"

        if badge_text:
            cleaned_badge = self.clean_text(badge_text)
            if cleaned_badge:
                verdict_l2 = map_rating_to_verdict_l2(cleaned_badge)
                return cleaned_badge, cleaned_badge, rating_scale_raw, verdict_l2, "html_badge"

        inferred = self.infer_verdict(*heuristic_sources)
        if inferred:
            verdict_l2 = map_rating_to_verdict_l2(inferred)
            return inferred, inferred, rating_scale_raw, verdict_l2, "inferred_heuristic"

        if cr_rating:
            return None, cr_rating, rating_scale_raw, None, "claimreview_jsonld"

        return None, None, rating_scale_raw, None, "missing"

    def archive_raw_response(
        self,
        response,
        canonical_url: str,
        jsonld_items: list[dict[str, Any]] | None = None,
    ) -> str | None:
        """Compute ``raw_sha256`` and persist ``RawArchive`` snapshot when enabled in settings."""
        raw_bytes = getattr(response, "body", b"") or b""
        if not raw_bytes:
            return None
        raw_sha256 = compute_sha256_bytes(raw_bytes)
        settings = getattr(self, "settings", None)
        if settings and settings.getbool("FACTCHECK_RAW_ARCHIVE_ENABLED", False):
            data_dir = Path(settings.get("FACTCHECK_DATA_DIR", "data"))
            archive = RawArchive(data_dir)
            archive.save(
                agency_id=self.agency_id or self.name,
                canonical_url=canonical_url,
                source_url=response.url,
                final_url=response.url,
                http_status=int(getattr(response, "status", 200)),
                raw_bytes=raw_bytes,
                jsonld_raw=jsonld_items or [],
            )
        return raw_sha256

    def infer_verdict(self, *values: Any) -> str | None:
        """Delegate to ``helpers.claimreview.infer_verdict()``."""
        return _cr.infer_verdict(*values)

    # -- Taxonomy (delegate to helpers.taxonomy) --

    def extract_taxonomy(self, *items: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
        """Delegate to ``helpers.taxonomy.extract_taxonomy()``."""
        return _tx.extract_taxonomy(*items)

    def extract_source_type(self, *items: dict[str, Any]) -> str | None:
        """Delegate to ``helpers.taxonomy.extract_source_type()``."""
        return _tx.extract_source_type(*items)

    def extract_language(self, response, *items: dict[str, Any]) -> str | None:
        """Delegate to ``helpers.taxonomy.extract_language()``."""
        return _tx.extract_language(response, *items)

    # -- Item builder --

    def build_item(
        self,
        source_url: str,
        title: str,
        published_at: str,
        canonical_url: Optional[str] = None,
        claim: Optional[str] = None,
        summary: Optional[str] = None,
        verdict: Optional[str] = None,
        rating: Optional[str] = None,
        author: Optional[str] = None,
        body: Optional[str] = None,
        language: Optional[str] = None,
        country: Optional[str] = None,
        topics: Optional[list[str]] = None,
        tags: Optional[list[str]] = None,
        entities: Optional[list[str]] = None,
        source_type: Optional[str] = None,
        response: Any = None,
        jsonld_items: Optional[list[dict[str, Any]]] = None,
        updated_at: Optional[str] = None,
        raw_sha256: Optional[str] = None,
        body_full: Optional[str] = None,
        body_source: Optional[str] = None,
        claim_reviewed_raw: Optional[str] = None,
        claim_source: Optional[str] = None,
        rating_raw: Optional[str] = None,
        rating_scale_raw: Optional[str] = None,
        verdict_l2: Optional[str] = None,
        verdict_source_status: Optional[str] = None,
        cited_urls: Optional[list[dict[str, Any]]] = None,
        media_clues: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        """Assemble a complete ``FactCheckItem`` v2.0.0 dictionary with provenance.

        Archives ``response`` via ``archive_raw_response()`` when ``raw_sha256`` is ``None``,
        resolves ``body_source``, ``claim_source``, ``claim_is_title_duplicate``,
        ``verdict_l2``, ``cited_urls``, and ``media_clues``.

        Returns:
            Dictionary matching ``FactCheckItem`` v2.0.0 fields (``run_id`` is added
            downstream by ``FactCheckPipeline``).
        """
        resolved_canonical = canonical_url or self.canonicalize(source_url)
        item_id = make_item_id(self.agency_id or self.name, resolved_canonical)
        jl_items = jsonld_items or []

        if raw_sha256 is None and response is not None:
            raw_sha256 = self.archive_raw_response(response, resolved_canonical, jl_items)

        resolved_body_full = body_full if body_full is not None else body
        if resolved_body_full is not None and not str(resolved_body_full).strip():
            resolved_body_full = None
        resolved_body_source = body_source
        if not resolved_body_full:
            resolved_body_source = "none"
        elif resolved_body_source is None:
            resolved_body_source = "html_container"

        resolved_claim_raw = claim_reviewed_raw
        resolved_claim_source = claim_source
        if resolved_claim_source is None:
            if resolved_claim_raw:
                resolved_claim_source = "claimreview_jsonld"
            elif claim and claim != title:
                resolved_claim_raw = claim
                resolved_claim_source = "html_claim_box"
            else:
                resolved_claim_source = "missing"

        claim_is_dup = bool(
            (resolved_claim_raw and title and resolved_claim_raw.strip() == title.strip())
            or (claim and title and claim.strip() == title.strip())
        )

        resolved_rating_raw = rating_raw if rating_raw is not None else (verdict or rating)
        resolved_verdict_l2 = (
            verdict_l2
            if verdict_l2 is not None
            else map_rating_to_verdict_l2(resolved_rating_raw or verdict)
        )
        resolved_verdict_status = verdict_source_status
        if resolved_verdict_status is None:
            resolved_verdict_status = "inferred_heuristic" if (verdict or rating_raw) else "missing"

        resolved_cited = (
            cited_urls
            if cited_urls is not None
            else (
                extract_cited_urls(response, *jl_items, agency_domains=self.allowed_domains)
                if response is not None
                else []
            )
        )
        resolved_clues = (
            media_clues
            if media_clues is not None
            else extract_media_clues(title, summary, resolved_body_full, resolved_cited)
        )

        return {
            "schema_version": SCHEMA_VERSION,
            "item_id": item_id,
            "agency_id": self.agency_id or self.name,
            "agency_name": self.agency_name or self.name,
            "spider": self.name,
            "source_url": source_url,
            "canonical_url": resolved_canonical,
            "title": title,
            "published_at": published_at,
            "updated_at": updated_at,
            "collected_at": utc_now_iso(),
            "raw_sha256": raw_sha256,
            "parser_version": PARSER_VERSION,
            "git_commit": get_git_commit(),
            "claim": claim,
            "claim_reviewed_raw": resolved_claim_raw,
            "claim_source": resolved_claim_source,
            "claim_is_title_duplicate": claim_is_dup,
            "spider_claim_policy": self.spider_claim_policy,
            "summary": summary,
            "body": body,
            "body_full": resolved_body_full,
            "body_source": resolved_body_source,
            "body_char_count": len(resolved_body_full) if resolved_body_full else 0,
            "verdict": verdict,
            "rating": rating,
            "rating_raw": resolved_rating_raw,
            "rating_scale_raw": rating_scale_raw,
            "verdict_l2": resolved_verdict_l2,
            "verdict_source_status": resolved_verdict_status,
            "verdict_mapping_version": VERDICT_MAPPING_VERSION,
            "author": author,
            "language": language,
            "country": country,
            "topics": topics or [],
            "tags": tags or [],
            "entities": entities or [],
            "source_type": source_type,
            "cited_urls": resolved_cited,
            "media_clues": resolved_clues,
            "agency_license_tier": self.agency_license_tier,
        }
