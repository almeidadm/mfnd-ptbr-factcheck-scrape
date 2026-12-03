"""Spider for E-farsas (``e_farsas``, ``pt_BR``)."""

from __future__ import annotations

from .base import BaseFactCheckSpider

VERDICT_TERMS = {"Falso", "Verdadeiro", "Impreciso", "Errado", "Verdade, mas"}


class EFarsasSpider(BaseFactCheckSpider):
    """Crawl E-farsas HTML listings; ``no_distinct_claim`` policy."""

    name = "e_farsas"
    agency_id = "e_farsas"
    agency_name = "E-farsas"
    allowed_domains = ["e-farsas.com", "www.e-farsas.com"]
    spider_claim_policy = "no_distinct_claim"
    body_selectors = ("#mvp-content-main", ".mvp-content-main", "article")
    start_urls = ["https://www.e-farsas.com/"]

    def parse(self, response):
        """Follow article links and ``Seguinte`` / ``/page/`` pagination."""
        for href in self._extract_article_links(response):
            yield response.follow(href, callback=self.parse_article)

        next_url = (
            response.xpath(
                "//div[contains(@class,'pagination')]//a[contains(., 'Seguinte')]/@href"
            ).get()
            or response.xpath(
                "//div[contains(@class,'pagination')]//a[contains(@href, '/page/')][1]/@href"
            ).get()
        )
        if next_url:
            yield response.follow(next_url, callback=self.parse)

    def parse_article(self, response):
        """Extract a ``FactCheckItem`` v2.0.0 record from an E-farsas article."""
        jsonld_items = self.extract_jsonld(response)
        article = self.pick_jsonld(jsonld_items, "ClaimReview", "NewsArticle", "Article", "WebPage")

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
        topics, tags, entities = self.extract_taxonomy(article)
        claim_review = self.pick_jsonld(jsonld_items, "ClaimReview")
        verdict, rating_raw, rating_scale_raw, verdict_l2, verdict_source_status = (
            self.extract_verdict_with_provenance(
                claim_review, heuristic_sources=tuple(topics + tags + [title, summary])
            )
        )
        rating = verdict
        topics = [topic for topic in topics if topic not in VERDICT_TERMS]
        claim = title
        claim_raw, claim_source = self.extract_claim_with_source(claim_review, article)
        author = self.extract_author(response, article)
        body, body_source = self.extract_body_with_source(response, article)
        updated_at = self.extract_updated_at(response, article)
        language = self.extract_language(response, article)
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

    def _extract_article_links(self, response) -> list[str]:
        links: list[str] = []
        seen: set[str] = set()
        for href in response.css(".mvp-main-blog-text > a[href]::attr(href)").getall():
            absolute = response.urljoin(href)
            if absolute in seen:
                continue
            seen.add(absolute)
            links.append(absolute)
        return links
