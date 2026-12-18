"""Domain models shared across ingestion stages."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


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


@dataclass(frozen=True)
class LocalDocument:
    """Persisted document and the metadata used for delta synchronization."""

    article_id: int
    filename: str
    path: Path
    content_sha256: str
    expected_chunks: int
    source_url: str
    source_updated_at: str


@dataclass(frozen=True)
class RemoteDocument:
    """File Search document metadata used to compare an uploaded document."""

    article_id: int
    document_name: str
    content_sha256: str
    source_url: str
    source_updated_at: str


@dataclass(frozen=True)
class SyncCounts:
    """Outcome counts emitted by one delta synchronization run."""

    added: int
    updated: int
    skipped: int
    embedded_files: int
    embedded_chunks: int
