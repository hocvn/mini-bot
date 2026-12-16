"""HTML cleanup and Markdown rendering for Zendesk articles."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from markdownify import markdownify

from optibot_ingest.models import Article, Document

NOISE_TAGS = ("nav", "header", "footer", "aside", "script", "style")
NOISE_TOKENS = ("nav", "advert", "banner")


def render_document(article: Article) -> Document:
    """Return clean, attributable Markdown for one support article."""
    soup = BeautifulSoup(article.body_html, "html.parser")
    for element in soup.find_all(NOISE_TAGS):
        element.decompose()
    for element in soup.find_all(True):
        labels = " ".join(element.get("class", [])) + " " + (element.get("id") or "")
        if any(token in labels.lower() for token in NOISE_TOKENS):
            element.decompose()
    for link in soup.find_all("a", href=True):
        link["href"] = urljoin(article.html_url, link["href"])

    slug = _slugify(article.title)
    content = markdownify(str(soup), heading_style="ATX").strip()
    markdown = f"# {article.title}\n\n{content}\n\nArticle URL: {article.html_url}\n"
    return Document(
        article_id=article.id,
        slug=slug,
        filename=f"{slug}-{article.id}.md",
        content=markdown,
        source_url=article.html_url,
        updated_at=article.updated_at,
    )


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "article"
