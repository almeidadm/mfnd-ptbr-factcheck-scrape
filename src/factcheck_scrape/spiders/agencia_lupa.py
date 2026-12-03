"""Spider for Agência Lupa (``agencia_lupa``, ``pt_BR``)."""

from __future__ import annotations

from .base import BaseFactCheckSpider

LUPA_BADGE_LABELS = frozenset(
    {
        "FALSO",
        "VERDADEIRO",
        "EXAGERADO",
        "INSUSTENTAVEL",
        "INSUSTENTÁVEL",
        "SUBESTIMADO",
        "CONTRADITORIO",
        "CONTRADITÓRIO",
        "VERDADEIRO, MAS",
        "AINDA E CEDO",
        "AINDA É CEDO",
        "DE OLHO",
    }
)


class AgenciaLupaSpider(BaseFactCheckSpider):
    """Crawl Agência Lupa ``/checagem/`` listings using ClaimReview JSON-LD and HTML badges."""

    name = "agencia_lupa"
    agency_id = "agencia_lupa"
    agency_name = "Agencia Lupa"
    allowed_domains = ["agencialupa.org", "www.agencialupa.org"]
    spider_claim_policy = "claimreview_or_none"
    body_selectors = (".post-content", ".entry-content", "article")
    start_urls = ["https://www.agencialupa.org/checagem/"]

    def parse(self, response):
        """Follow ``/checagem/`` article links and ``rel='next'`` pagination."""
        for href in self._extract_article_links(response):
            yield response.follow(href, callback=self.parse_article)

        next_url = self.meta_first(
            response,
            "link[rel='next']::attr(href)",
            "a.next.page-numbers::attr(href)",
        )
        if next_url:
            yield response.follow(next_url, callback=self.parse)

    def parse_article(self, response):
        """Extract a ``FactCheckItem`` v2.0.0 record from an Agência Lupa article."""
        jsonld_items = self.extract_jsonld(response)
        claim_review = self.pick_jsonld(jsonld_items, "ClaimReview")
        article = self.pick_jsonld(jsonld_items, "NewsArticle", "Article", "WebPage")

        title = self.first_text(
            claim_review.get("headline"),
            article.get("headline"),
            claim_review.get("name"),
            article.get("name"),
            self.meta_first(
                response,
                "h1::text",
                "meta[property='og:title']::attr(content)",
                "title::text",
            ),
        )
        published_at = self.first_text(
            claim_review.get("datePublished"),
            article.get("datePublished"),
            article.get("dateModified"),
            self.meta_first(
                response,
                "meta[property='article:published_time']::attr(content)",
                "time::attr(datetime)",
            ),
        )
        canonical_url = self.extract_canonical_url(response, claim_review, article)
        summary = self.first_text(
            claim_review.get("reviewBody"),
            article.get("description"),
            article.get("alternateName"),
            article.get("abstract"),
            self.meta_first(
                response,
                "meta[name='description']::attr(content)",
                "meta[property='og:description']::attr(content)",
            ),
        )
        badge_text, multi_badge = self._extract_lupa_badge(response)
        verdict, rating_raw, rating_scale_raw, verdict_l2, verdict_source_status = (
            self.extract_verdict_with_provenance(
                claim_review,
                badge_text=badge_text,
                heuristic_sources=(title, summary),
            )
        )
        if multi_badge:
            verdict_l2 = "enganoso_misto"
        _, cr_rating = self.extract_verdict_and_rating(claim_review)
        rating = cr_rating or verdict
        claim = self.first_text(
            claim_review.get("claimReviewed"), article.get("claimReviewed"), title, summary
        )
        claim_raw, claim_source = self.extract_claim_with_source(claim_review, article)
        author = self.extract_author(response, claim_review, article)
        body, body_source = self.extract_body_with_source(response, claim_review, article)
        updated_at = self.extract_updated_at(response, claim_review, article)
        language = self.extract_language(response, claim_review, article)
        topics, tags, entities = self.extract_taxonomy(claim_review, article)
        keyword_content = response.css("meta[name='keywords']::attr(content)").get()
        tags = self.unique_list(tags + self.split_keywords(keyword_content))
        source_type = self.extract_source_type(claim_review, article)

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
        selectors = (
            "div.archive-body article a.feed-link::attr(href)",
            "a.feed-link::attr(href)",
        )
        for selector in selectors:
            for href in response.css(selector).getall():
                absolute = response.urljoin(href)
                if absolute in seen:
                    continue
                seen.add(absolute)
                links.append(absolute)
        return links

    def _extract_lupa_badge(self, response) -> tuple[str | None, bool]:
        raw_labels = response.css(".custom-block .block-text strong::text").getall()
        unique: list[str] = []
        seen: set[str] = set()
        for raw in raw_labels:
            cleaned = self.clean_text(raw)
            if not cleaned:
                continue
            upper = cleaned.upper()
            if upper not in LUPA_BADGE_LABELS:
                continue
            if upper not in seen:
                seen.add(upper)
                unique.append(upper)
        if not unique:
            return None, False
        if len(unique) == 1:
            return unique[0], False
        return f"Múltiplas etiquetas: {'; '.join(unique)}", True
