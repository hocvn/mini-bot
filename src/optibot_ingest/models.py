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
