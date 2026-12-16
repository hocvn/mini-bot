"""Incremental synchronization between local Markdown and a vector store."""

from __future__ import annotations

from optibot_ingest.models import LocalDocument, SyncCounts
from optibot_ingest.openai_store import OpenAIVectorStore


def sync_documents(
    local_documents: dict[int, LocalDocument], store: OpenAIVectorStore
) -> SyncCounts:
    """Upload only new or changed documents and preserve valid replacements on errors."""
    remote_documents = store.list_documents()
    added = updated = skipped = embedded_files = embedded_chunks = 0

    for article_id in sorted(local_documents):
        local = local_documents[article_id]
        remote = remote_documents.get(article_id)
        if remote is None:
            store.upload(local)
            added += 1
        elif remote.content_sha256 == local.content_sha256:
            skipped += 1
            continue
        else:
            store.upload(local)
            store.delete(remote)
            updated += 1
        embedded_files += 1
        embedded_chunks += local.expected_chunks

    return SyncCounts(added, updated, skipped, embedded_files, embedded_chunks)
