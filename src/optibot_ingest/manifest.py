"""Persist rendered documents and their deterministic delta manifest."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from optibot_ingest.chunking import estimate_chunks
from optibot_ingest.models import Document, LocalDocument


def write_documents(
    documents: list[Document], output_dir: Path
) -> dict[int, LocalDocument]:
    """Write Markdown files and a sorted manifest beside their output directory."""
    output_dir.mkdir(parents=True, exist_ok=True)
    local_documents = {
        document.article_id: _write_document(document, output_dir)
        for document in documents
    }
    _atomic_write(
        output_dir.parent / "manifest.json",
        json.dumps(
            {
                str(article_id): {
                    "content_sha256": local.content_sha256,
                    "expected_chunks": local.expected_chunks,
                    "filename": local.filename,
                    "source_url": local.source_url,
                    "source_updated_at": local.source_updated_at,
                }
                for article_id, local in sorted(local_documents.items())
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
    )
    return local_documents


def _write_document(document: Document, output_dir: Path) -> LocalDocument:
    path = output_dir / document.filename
    _atomic_write(path, document.content)
    return LocalDocument(
        article_id=document.article_id,
        filename=document.filename,
        path=path,
        content_sha256=hashlib.sha256(document.content.encode()).hexdigest(),
        expected_chunks=estimate_chunks(document.content),
        source_url=document.source_url,
        source_updated_at=document.updated_at,
    )


def _atomic_write(path: Path, content: str) -> None:
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as file:
        file.write(content)
        temp_path = Path(file.name)
    os.replace(temp_path, path)
