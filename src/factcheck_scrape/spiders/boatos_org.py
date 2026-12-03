"""Spider for Boatos.org (``boatos_org``, ``pt_BR``)."""

from __future__ import annotations

import re
from datetime import datetime

import scrapy

from .base import BaseFactCheckSpider


class BoatosOrgSpider(BaseFactCheckSpider):
    """Crawl Boatos.org annual XML sitemaps (2013–present); ``title_strip_boato`` policy."""

    name = "boatos_org"
    agency_id = "boatos_org"
    agency_name = "Boatos.org"
    allowed_domains = ["boatos.org", "www.boatos.org"]
    spider_claim_policy = "title_strip_boato"
    body_selectors = (".entry-content", "article")

    def __init__(self, min_year: int | None = None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.min_year = int(min_year) if min_year is not None else 2013

    def start_requests(self):
        """Yield annual sitemap requests from ``self.min_year`` through the current year."""
        current_year = datetime.now().year
        for year in range(self.min_year, current_year + 1):
            url = f"https://www.boatos.org/sitemap-posttype-post.{year}.xml"
            yield scrapy.Request(url, callback=self.parse_sitemap)

    def parse(self, response):
        """Delegate sitemap responses to ``parse_sitemap()``."""
        yield from self.parse_sitemap(response)

    def parse_sitemap(self, response):
        """Recurse into nested sitemaps or follow article URLs to ``parse_article()``."""
        sitemap_links = response.xpath(
            "//*[local-name()='sitemap']/*[local-name()='loc']/text()"
        ).getall()
        if sitemap_links:
            for loc in sitemap_links:
                yield response.follow(loc, callback=self.parse_sitemap)
            return

        for loc in response.xpath("//*[local-name()='url']/*[local-name()='loc']/text()").getall():
            yield response.follow(loc, callback=self.parse_article)

    def parse_article(self, response):
        """Extract a ``FactCheckItem`` v2.0.0 record from a Boatos.org article."""
        jsonld_items = self.extract_jsonld(response)
        article = self.pick_jsonld(jsonld_items, "NewsArticle", "Article", "WebPage")

        title = self.first_text(
            article.get("headline"),
            article.get("name"),
            self.meta_first(
                response,
                "meta[property='og:title']::attr(content)",
                "h1::text",
                "title::text",
            ),
        )
        published_at = self.first_text(
            article.get("datePublished"),
            self.meta_first(response, "meta[property='article:published_time']::attr(content)"),
            article.get("dateModified"),
        )
        canonical_url = self.extract_canonical_url(response, article)
        summary = self.first_text(
            article.get("description"),
            self.meta_first(
                response,
                "meta[name='description']::attr(content)",
                "meta[property='og:description']::attr(content)",
            ),
        )
        verdict, rating_raw, rating_scale_raw, verdict_l2, verdict_source_status = (
            self.extract_verdict_with_provenance(
                {}, heuristic_sources=(title, summary)
            )
        )
        rating = verdict
        claim = self._extract_claim(title, summary)
        claim_raw, claim_source = self.extract_claim_with_source(
            {}, article, explicit_claim=claim, explicit_source="title_explicit"
        )
        author = self.extract_author(response, article)
        body, body_source = self.extract_body_with_source(response, article)
        updated_at = self.extract_updated_at(response, article)
        language = self.extract_language(response, article)
        topics, tags, entities = self.extract_taxonomy(article)
        source_type = self.extract_source_type(article)

        if not self.validate_extracted_article(
            response,
            title=title,
            published_at=published_at,
            canonical_url=canonical_url,
        ):
            return

        yield self.build_item(
            source_url=response.url,
            canonical_url=canonical_url,
            title=title,
            published_at=published_at,
            claim=claim,
            summary=summary,
            verdict=verdict,
            rating=rating,
            author=author,
            body=body,
            language=language,
            country="BR",
            topics=topics,
            tags=tags,
            entities=entities,
            source_type=source_type,
            response=response,
            jsonld_items=jsonld_items,
            updated_at=updated_at,
            body_full=body,
            body_source=body_source,
            claim_reviewed_raw=claim_raw,
            claim_source=claim_source,
            rating_raw=rating_raw,
            rating_scale_raw=rating_scale_raw,
            verdict_l2=verdict_l2,
            verdict_source_status=verdict_source_status,
        )

    def _extract_claim(self, title: str | None, summary: str | None) -> str | None:
        if not title:
            return summary
        return re.sub(r"\s+#boato\b", "", title, flags=re.IGNORECASE).strip()
