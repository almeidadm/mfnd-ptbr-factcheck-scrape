from __future__ import annotations

from pathlib import Path

from factcheck_scrape.raw_archive import RawArchive
from factcheck_scrape.reparser import reparse_from_raw


def test_raw_archive_and_offline_reparse(tmp_path: Path) -> None:
    html = """
    <html>
      <head>
        <title>Checagem teste</title>
        <script type="application/ld+json">
        {
          "@context": "https://schema.org",
          "@type": "ClaimReview",
          "url": "https://www.agencialupa.org/checagem/2026/12/01/teste/",
          "datePublished": "2026-12-01T10:00:00+00:00",
          "claimReviewed": "Pix sera taxado em 10%",
          "reviewRating": {"@type": "Rating", "alternateName": "Falso"}
        }
        </script>
      </head>
      <body>
        <article>
          <h1>Checagem teste</h1>
          <p>Texto completo com <strong>negrito</strong> e <a href="https://youtu.be/dQw4w9WgXcQ">link</a>.</p>
        </article>
      </body>
    </html>
    """.encode("utf-8")

    archive = RawArchive(tmp_path)
    rec = archive.save(
        agency_id="agencia_lupa",
        canonical_url="https://www.agencialupa.org/checagem/2026/12/01/teste",
        source_url="https://www.agencialupa.org/checagem/2026/12/01/teste/",
        final_url="https://www.agencialupa.org/checagem/2026/12/01/teste/",
        http_status=200,
        raw_bytes=html,
    )
    assert rec.html_path.exists()
    assert rec.meta_path.exists()

    summary = reparse_from_raw(tmp_path, run_id="reparse-test-01", agency_id="agencia_lupa")
    assert summary["processed"] == 1
    assert summary["stored"] == 1
    assert summary["errors"] == 0
    items_path = tmp_path / "runs" / "reparse-test-01" / "items.jsonl"
    assert items_path.exists()
    content = items_path.read_text(encoding="utf-8")
    assert "Texto completo com negrito e link." in content
    assert '"verdict_l2": "falso"' in content


def test_reparse_resolves_reuters_agency_id(tmp_path: Path) -> None:
    html = """
    <html>
      <head>
        <title>Checagem Reuters</title>
        <script type="application/ld+json">
        {
          "@context": "https://schema.org",
          "@type": "ClaimReview",
          "url": "https://www.reuters.com/fact-check/portugues/teste-1/",
          "datePublished": "2026-12-01T10:00:00+00:00",
          "claimReviewed": "Alegacao teste",
          "reviewRating": {"@type": "Rating", "alternateName": "Falso"}
        }
        </script>
      </head>
      <body><article><p>Corpo completo da checagem Reuters.</p></article></body>
    </html>
    """.encode("utf-8")

    archive = RawArchive(tmp_path)
    archive.save(
        agency_id="reuters",
        canonical_url="https://www.reuters.com/fact-check/portugues/teste-1",
        source_url="https://www.reuters.com/fact-check/portugues/teste-1/",
        final_url="https://www.reuters.com/fact-check/portugues/teste-1/",
        http_status=200,
        raw_bytes=html,
    )
    summary = reparse_from_raw(tmp_path, run_id="reparse-reuters-01", agency_id="reuters")
    assert summary["processed"] == 1
    assert summary["stored"] == 1
    assert summary["errors"] == 0
