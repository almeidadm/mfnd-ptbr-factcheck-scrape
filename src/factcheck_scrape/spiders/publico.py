"""Disabled ``pt_PT`` spider for Público (``enabled = False``, historical reference)."""

from __future__ import annotations

import re
from urllib.parse import urljoin

import scrapy

from .base import BaseFactCheckSpider

# Hub oficial de fact-checking do Público: lista a produção recente de "Prova dos
# Factos" (artigos e vídeos). Substitui a descoberta via sitemapindex (326 arquivos
# desde 1991): aquela exigia percorrer o site inteiro atrás de artigos com a keyword
# "prova dos factos" — centenas de milhares de páginas por run (a run de 2026-08-26
# ficou dias nisso e não extraiu nada).
#
# As páginas do site exigem JS: para clientes HTTP simples os artigos devolvem 202
# com corpo vazio (challenge). Só o fallback Scrapling (browser) passa — por isso
# todo request deste spider usa meta={"scrapling": {"enabled": True}} e 202 entra na
# lista de status bloqueados via custom_settings.
PROVA_DOS_FACTOS_URL = "https://www.publico.pt/prova-dos-factos"

# O wait_selector faz o Scrapling segurar a resposta até o conteúdo de verdade
# aparecer (JSON-LD existe tanto na listagem quanto nos artigos) em vez de devolver a
# página de challenge. O primeiro fetch da sessão demora 1-3 min para resolver o
# challenge (o servidor segura a conexão e passa nas tentativas seguintes do engine);
# os fetches seguintes, com cookies já estabelecidos, voltam em segundos.
PUBLICO_WAIT_SELECTOR = "script[type='application/ld+json']"

ARTICLE_URL_RE = re.compile(r"https://www\.publico\.pt/\d{4}/\d{2}/\d{2}/")


class PublicoSpider(BaseFactCheckSpider):
    """Historical ``pt_PT`` spider for Público Prova dos Factos (disabled since 2026-11-06)."""

    name = "publico"
    agency_id = "publico"
    agency_name = "Publico"
    enabled = False  # Fora do escopo pt_BR desde 2026-11-06.
    allowed_domains = ["publico.pt", "www.publico.pt"]
    start_urls = [PROVA_DOS_FACTOS_URL]

    custom_settings = {
        # O middleware só aciona o Scrapling para status listados aqui; o default
        # é [403, 429, 503] e não cobre o 202 do Público.
        "FACTCHECK_SCRAPLING_BLOCK_STATUSES": [202, 403, 429, 503],
        # Uma única sessão de browser no middleware: requests concorrentes disputariam
        # o mesmo contexto de página.
        "CONCURRENT_REQUESTS_PER_DOMAIN": 1,
    }

    def start_requests(self):
        """Yield initial hub request with opt-in Scrapling metadata."""
        for url in self.start_urls:
            yield scrapy.Request(url, callback=self.parse, meta=self._scrapling_meta())

    def parse(self, response):
        """Delegate hub listing responses to ``parse_listing()``."""
        yield from self.parse_listing(response)

    def parse_listing(self, response):
        """Extract unique article URLs from the Prova dos Factos hub."""
        seen: set[str] = set()
        for href in response.css("a::attr(href)").getall():
            absolute = urljoin(response.url, href)
            if not ARTICLE_URL_RE.match(absolute):
                continue
            if "/newsletter/" in absolute or absolute in seen:
                continue
            seen.add(absolute)
            yield response.follow(
                absolute,
                callback=self.parse_article,
                meta=self._scrapling_meta(),
            )

    def _scrapling_meta(self) -> dict:
        return {
            "scrapling": {
                "enabled": True,
                "wait_selector": PUBLICO_WAIT_SELECTOR,
                # Sem os headers do request Scrapy o WAF nunca passa o challenge
                # (responde 202 para sempre); com o fingerprint limpo do browser
                # stealth, passa após 1-2 tentativas do engine.
                "omit_request_headers": True,
            }
        }

    def parse_article(self, response):
        """Extract a ``FactCheckItem`` v2.0.0 record from a Público article."""
        if "/newsletter/" in response.url:
            return

        if not self._is_prova_dos_factos(response):
            return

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
            article.get("dateCreated"),
            article.get("dateModified"),
            self.meta_first(response, "meta[property='article:published_time']::attr(content)"),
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
        keywords = self.split_keywords(response.css("meta[name='keywords']::attr(content)").get())
        verdict = self.infer_verdict(title, *keywords)
        rating = verdict
        claim = self._extract_claim(title)
        author = self.extract_author(response, article)
        body = self.extract_body(response, article)
        language = self.extract_language(response, article)
        topics, tags, entities = self.extract_taxonomy(article)
        news_keyword_content = response.css("meta[name='news_keywords']::attr(content)").get()
        tags = self.unique_list(tags + keywords + self.split_keywords(news_keyword_content))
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
            country="PT",
            topics=topics,
            tags=tags,
            entities=entities,
            source_type=source_type,
        )

    def _is_prova_dos_factos(self, response) -> bool:
        keywords = self.first_text(
            response.css("meta[name='keywords']::attr(content)").get(),
            response.css("meta[name='news_keywords']::attr(content)").get(),
        )
        if not keywords:
            return False
        return "prova dos factos" in keywords.lower()

    def _extract_claim(self, title: str | None) -> str | None:
        if not title:
            return None
        return re.sub(
            r"\s+(Verdadeiro|Falso|Errado|Impreciso|Verdade,?\s*mas)$",
            "",
            title,
            flags=re.IGNORECASE,
        ).strip()
