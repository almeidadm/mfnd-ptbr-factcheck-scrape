from __future__ import annotations

from factcheck_scrape.multimodal import (
    classify_platform,
    extract_cited_urls,
    extract_media_clues,
    extract_youtube_video_id,
)
from tests.helpers import make_html_response


def test_extract_youtube_video_id_variants() -> None:
    assert extract_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_video_id("https://youtu.be/dQw4w9WgXcQ?t=10") == "dQw4w9WgXcQ"
    assert extract_youtube_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_video_id("https://www.youtube.com/embed/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_video_id("https://example.com/watch?v=dQw4w9WgXcQ") is None
    assert extract_youtube_video_id("https://www.youtube.com/watch?v=short") is None


def test_classify_platform() -> None:
    assert classify_platform("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "youtube_short"
    assert classify_platform("https://youtu.be/dQw4w9WgXcQ") == "youtube_video"
    assert classify_platform("https://www.instagram.com/p/abc/") == "instagram"
    assert classify_platform("https://x.com/user/status/123") == "x_twitter"


def test_extract_cited_urls_and_media_clues() -> None:
    html = """
    <html><body>
      <article>
        <p>Veja o <a href="https://www.youtube.com/watch?v=dQw4w9WgXcQ&utm_source=x">vídeo</a>
        e <a href="https://agencialupa.org/interna">link interno</a>.</p>
      </article>
    </body></html>
    """
    resp = make_html_response("https://agencialupa.org/checagem/1", html)
    jsonld = {
        "@type": "ClaimReview",
        "itemReviewed": {"appearance": [{"url": "https://youtu.be/abc12345678"}]},
    }
    cited = extract_cited_urls(resp, jsonld, agency_domains=["agencialupa.org"])
    yt_ids = {c["youtube_video_id"] for c in cited}
    assert yt_ids == {"dQw4w9WgXcQ", "abc12345678"}
    assert all("agencialupa.org" not in c["canonical_url"] for c in cited)

    clues = extract_media_clues(
        title="Vídeo mostra montagem",
        summary=None,
        body_full="Print circula no WhatsApp.",
        cited_urls=cited,
    )
    assert "video" in clues
    assert "image" in clues
    assert "screenshot" in clues
