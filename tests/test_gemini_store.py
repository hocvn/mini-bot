from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from optibot_ingest.gemini_store import GeminiFileSearchStore
from optibot_ingest.models import LocalDocument, RemoteDocument


def test_upload_imports_markdown_with_delta_metadata(tmp_path: Path) -> None:
    path = tmp_path / "youtube-123.md"
    path.write_text("# YouTube\n", encoding="utf-8")
    local = LocalDocument(123, path.name, path, "abc123", 1, "https://example.test/123", "2026-01-01T00:00:00Z")
    client = MagicMock()
    client.files.upload.return_value = SimpleNamespace(name="files/123")
    client.file_search_stores.import_file.return_value = SimpleNamespace(done=True)
    client.file_search_stores.documents.list.return_value = [
        SimpleNamespace(name="fileSearchStores/optibot/documents/123", custom_metadata=[
            SimpleNamespace(key="article_id", string_value="123"),
            SimpleNamespace(key="content_sha256", string_value="abc123"),
            SimpleNamespace(key="source_url", string_value=local.source_url),
            SimpleNamespace(key="source_updated_at", string_value=local.source_updated_at),
        ])
    ]

    remote = GeminiFileSearchStore(client, "fileSearchStores/optibot").upload(local)

    assert remote.document_name.endswith("/123")
    assert client.file_search_stores.import_file.call_args.kwargs["config"]["custom_metadata"][1] == {"key": "content_sha256", "string_value": "abc123"}


def test_upload_polls_pending_operation_and_uses_response_document_name(
    tmp_path: Path,
) -> None:
    path = tmp_path / "youtube-456.md"
    path.write_text("# YouTube\n", encoding="utf-8")
    local = LocalDocument(
        456, path.name, path, "def456", 1, "https://example.test/456", "2026-01-01T00:00:00Z"
    )
    client = MagicMock()
    client.files.upload.return_value = SimpleNamespace(name="files/456")
    pending = SimpleNamespace(done=False)
    finished = SimpleNamespace(
        done=True,
        error=None,
        response=SimpleNamespace(document_name="fileSearchStores/optibot/documents/456"),
    )
    client.file_search_stores.import_file.return_value = pending
    client.operations.get.return_value = finished

    remote = GeminiFileSearchStore(
        client, "fileSearchStores/optibot", poll_interval_seconds=0
    ).upload(local)

    assert remote.document_name == "fileSearchStores/optibot/documents/456"
    client.operations.get.assert_called_once_with(pending)


def test_upload_raises_when_import_operation_errors(tmp_path: Path) -> None:
    path = tmp_path / "broken.md"
    path.write_text("# Broken\n", encoding="utf-8")
    local = LocalDocument(
        789, path.name, path, "ghi789", 1, "https://example.test/789", "2026-01-01T00:00:00Z"
    )
    client = MagicMock()
    client.files.upload.return_value = SimpleNamespace(name="files/789")
    client.file_search_stores.import_file.return_value = SimpleNamespace(
        done=True, error={"message": "invalid file"}
    )

    with pytest.raises(RuntimeError, match="Gemini import failed"):
        GeminiFileSearchStore(client, "fileSearchStores/optibot").upload(local)


def test_list_documents_maps_custom_metadata() -> None:
    client = MagicMock()
    client.file_search_stores.documents.list.return_value = [
        SimpleNamespace(name="fileSearchStores/optibot/documents/123", custom_metadata=[
            SimpleNamespace(key="article_id", string_value="123"),
            SimpleNamespace(key="content_sha256", string_value="abc123"),
            SimpleNamespace(key="source_url", string_value="https://example.test/123"),
            SimpleNamespace(key="source_updated_at", string_value="2026-01-01T00:00:00Z"),
        ])
    ]

    documents = GeminiFileSearchStore(client, "fileSearchStores/optibot").list_documents()

    assert documents[123].content_sha256 == "abc123"


def test_ensure_store_creates_when_unset_and_validates_configured_once() -> None:
    client = MagicMock()
    client.file_search_stores.create.return_value = SimpleNamespace(
        name="fileSearchStores/created"
    )
    created_store = GeminiFileSearchStore(client)
    assert created_store.ensure_store() == "fileSearchStores/created"
    assert created_store.ensure_store() == "fileSearchStores/created"
    client.file_search_stores.create.assert_called_once()

    existing_store = GeminiFileSearchStore(client, "fileSearchStores/existing")
    assert existing_store.ensure_store() == "fileSearchStores/existing"
    assert existing_store.ensure_store() == "fileSearchStores/existing"
    client.file_search_stores.get.assert_called_once_with(
        name="fileSearchStores/existing"
    )


def test_delete_force_deletes_remote_document() -> None:
    client = MagicMock()
    remote = RemoteDocument(
        article_id=123,
        document_name="fileSearchStores/optibot/documents/123",
        content_sha256="abc123",
        source_url="https://example.test/123",
        source_updated_at="2026-01-01T00:00:00Z",
    )

    GeminiFileSearchStore(client, "fileSearchStores/optibot").delete(remote)

    client.file_search_stores.documents.delete.assert_called_once_with(
        name="fileSearchStores/optibot/documents/123", config={"force": True}
    )
