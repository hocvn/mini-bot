from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from optibot_ingest.models import LocalDocument
from optibot_ingest.openai_store import OpenAIVectorStore


def test_upload_creates_file_then_attaches_with_article_attributes(tmp_path: Path) -> None:
    """An uploaded file must retain the hash and source metadata used for deltas."""
    path = tmp_path / "youtube-123.md"
    path.write_text("# YouTube\n", encoding="utf-8")
    local = LocalDocument(
        article_id=123,
        filename=path.name,
        path=path,
        content_sha256="abc123",
        expected_chunks=1,
        source_url="https://support.optisigns.com/hc/articles/123",
        source_updated_at="2026-01-01T00:00:00Z",
    )
    client = MagicMock()
    client.files.create.return_value = SimpleNamespace(id="file_123")
    client.vector_stores.files.create.return_value = SimpleNamespace(id="file_123")

    remote = OpenAIVectorStore(client, "vs_123").upload(local)

    assert remote.file_id == "file_123"
    assert client.vector_stores.files.create.call_args.kwargs == {
        "file_id": "file_123",
        "attributes": {
            "article_id": "123",
            "content_sha256": "abc123",
            "source_url": local.source_url,
            "source_updated_at": local.source_updated_at,
        },
        "chunking_strategy": {
            "type": "static",
            "static": {"max_chunk_size_tokens": 800, "chunk_overlap_tokens": 200},
        },
    }


def test_list_documents_maps_vector_store_file_attributes() -> None:
    """Remote metadata must reconstruct the local article identity for syncing."""
    client = MagicMock()
    client.vector_stores.files.list.return_value = SimpleNamespace(
        data=[
            SimpleNamespace(
                id="file_123",
                attributes={
                    "article_id": "123",
                    "content_sha256": "abc123",
                    "source_url": "https://support.optisigns.com/hc/articles/123",
                    "source_updated_at": "2026-01-01T00:00:00Z",
                },
            )
        ],
        has_next_page=lambda: False,
    )

    documents = OpenAIVectorStore(client, "vs_123").list_documents()

    assert documents[123].file_id == "file_123"
    assert documents[123].content_sha256 == "abc123"


def test_ensure_store_validates_a_configured_store_once() -> None:
    """A typo in the configured vector-store ID must fail before uploads begin."""
    client = MagicMock()
    store = OpenAIVectorStore(client, "vs_123")

    assert store.ensure_store() == "vs_123"
    assert store.ensure_store() == "vs_123"
    client.vector_stores.retrieve.assert_called_once_with("vs_123")
    client.vector_stores.create.assert_not_called()
