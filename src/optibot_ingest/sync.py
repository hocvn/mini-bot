"""Incremental synchronization between local Markdown and a vector store."""

from __future__ import annotations

import logging

from optibot_ingest.gemini_store import GeminiFileSearchStore
from optibot_ingest.models import LocalDocument, SyncCounts

LOGGER = logging.getLogger(__name__)


def sync_documents(
    local_documents: dict[int, LocalDocument], store: GeminiFileSearchStore
) -> SyncCounts:
    """Upload only new or changed documents and preserve valid replacements on errors."""
    remote_documents = store.list_documents()
    added = updated = skipped = embedded_files = embedded_chunks = 0
    ordered_ids = sorted(local_documents)
    total = len(ordered_ids)

    for index, article_id in enumerate(ordered_ids, start=1):
        local = local_documents[article_id]
        remote = remote_documents.get(article_id)
        if remote is None:
            store.upload(local)
            added += 1
            action = "added"
        elif remote.content_sha256 == local.content_sha256:
            skipped += 1
            LOGGER.info("[%s/%s] skipped %s", index, total, local.filename)
            continue
        else:
            store.upload(local)
            store.delete(remote)
            updated += 1
            action = "updated"
        embedded_files += 1
        embedded_chunks += local.expected_chunks
        LOGGER.info("[%s/%s] %s %s", index, total, action, local.filename)

    return SyncCounts(added, updated, skipped, embedded_files, embedded_chunks)
