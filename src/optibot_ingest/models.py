"""Domain models shared across ingestion stages."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Article:
    """Usable source record returned by the Zendesk Help Center API."""

    id: int
    title: str
    body_html: str
    html_url: str
    updated_at: str


@dataclass(frozen=True)
class Document:
    """Clean Markdown ready to write and upload."""

    article_id: int
    slug: str
    filename: str
    content: str
    source_url: str
    updated_at: str
