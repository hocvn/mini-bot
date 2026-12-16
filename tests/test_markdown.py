from __future__ import annotations

from optibot_ingest.markdown import render_document
from optibot_ingest.models import Article


def test_render_document_removes_navigation_and_preserves_article_content() -> None:
    """Navigation noise must not leak into searchable support content."""
    article = Article(
        id=123,
        title="Add a YouTube Video",
        body_html="""
            <nav>Navigation</nav>
            <h1>Add a YouTube Video</h1>
            <p>Read the <a href="/hc/en-us/articles/456">guide</a>.</p>
            <pre><code>https://youtu.be/example</code></pre>
            <aside class="advertisement">Buy now</aside>
        """,
        html_url="https://support.optisigns.com/hc/en-us/articles/123",
        updated_at="2026-01-01T00:00:00Z",
    )

    document = render_document(article)

    assert "Navigation" not in document.content
    assert "Buy now" not in document.content
    assert "# Add a YouTube Video" in document.content
    assert "[guide](https://support.optisigns.com/hc/en-us/articles/456)" in document.content
    assert "```" in document.content
    assert "https://youtu.be/example" in document.content


def test_render_document_adds_citation_and_unique_id_suffixed_filename() -> None:
    """Each vector-store document needs an explicit source URL and collision-safe name."""
    article = Article(
        id=123,
        title="Add a YouTube Video!",
        body_html="<p>Instructions</p>",
        html_url="https://support.optisigns.com/hc/en-us/articles/123",
        updated_at="2026-01-01T00:00:00Z",
    )

    document = render_document(article)

    assert document.filename == "add-a-youtube-video-123.md"
    assert document.content.endswith(
        "Article URL: https://support.optisigns.com/hc/en-us/articles/123\n"
    )
