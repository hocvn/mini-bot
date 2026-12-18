from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from optibot_ingest.models import LocalDocument, RemoteDocument, SyncCounts
from optibot_ingest.sync import sync_documents


def _local(article_id: int, content_sha256: str, chunks: int) -> LocalDocument:
    return LocalDocument(
        article_id=article_id,
        filename=f"article-{article_id}.md",
        path=Path(f"article-{article_id}.md"),
        content_sha256=content_sha256,
        expected_chunks=chunks,
        source_url=f"https://support.optisigns.com/hc/articles/{article_id}",
        source_updated_at="2026-01-02T00:00:00Z",
    )


def _remote(article_id: int, content_sha256: str) -> RemoteDocument:
    return RemoteDocument(
        article_id=article_id,
        document_name=f"fileSearchStores/optibot/documents/{article_id}",
        content_sha256=content_sha256,
        source_url=f"https://support.optisigns.com/hc/articles/{article_id}",
        source_updated_at="2026-01-01T00:00:00Z",
    )


def test_sync_counts_new_changed_and_hash_equal_documents() -> None:
    """Only missing and changed content should be embedded during a daily run."""
    local_documents = {
        1: _local(1, "new", 2),
        2: _local(2, "changed", 3),
        3: _local(3, "same", 1),
    }
    store = MagicMock()
    store.list_documents.return_value = {2: _remote(2, "old"), 3: _remote(3, "same")}

    counts = sync_documents(local_documents, store)

    assert counts == SyncCounts(
        added=1, updated=1, skipped=1, embedded_files=2, embedded_chunks=5
    )
    assert store.upload.call_args_list == [
        ((local_documents[1],),),
        ((local_documents[2],),),
    ]
    store.delete.assert_called_once_with(store.list_documents.return_value[2])


def test_sync_does_not_delete_changed_remote_document_when_upload_fails() -> None:
    """A failed replacement must leave the last known-good remote file intact."""
    changed = _local(2, "changed", 3)
    store = MagicMock()
    store.list_documents.return_value = {2: _remote(2, "old")}
    store.upload.side_effect = RuntimeError("upload failed")

    with pytest.raises(RuntimeError, match="upload failed"):
        sync_documents({2: changed}, store)

    store.delete.assert_not_called()
