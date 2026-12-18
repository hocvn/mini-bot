"""Minimal Gemini File Search store adapter used by the daily job."""

from __future__ import annotations

import time
from typing import Any

from optibot_ingest.models import LocalDocument, RemoteDocument

CHUNKING_CONFIG = {
    "white_space_config": {"max_tokens_per_chunk": 500, "max_overlap_tokens": 50}
}


class GeminiFileSearchStore:
    """Upload Markdown files to a Gemini File Search store and manage metadata."""

    def __init__(
        self,
        client: Any,
        store_name: str | None = None,
        poll_interval_seconds: float = 1.0,
    ) -> None:
        self._client = client
        self._store_name = store_name
        self._poll_interval_seconds = poll_interval_seconds
        self._validated = False

    def ensure_store(self) -> str:
        """Return the configured store name or create a new store once."""
        if self._store_name is None:
            store = self._client.file_search_stores.create(
                config={"display_name": "OptiBot Knowledge Base"}
            )
            self._store_name = store.name
        elif not self._validated:
            self._client.file_search_stores.get(name=self._store_name)
        self._validated = True
        return self._store_name

    def list_documents(self) -> dict[int, RemoteDocument]:
        """Return remote File Search documents that carry this job's metadata."""
        store_name = self.ensure_store()
        documents: dict[int, RemoteDocument] = {}
        for item in self._client.file_search_stores.documents.list(parent=store_name):
            remote = _parse_remote_document(item)
            if remote is not None:
                documents[remote.article_id] = remote
        return documents

    def upload(self, local: LocalDocument) -> RemoteDocument:
        """Upload a Markdown file via Files API and import it into File Search."""
        store_name = self.ensure_store()
        uploaded = self._client.files.upload(
            file=local.path,
            config={"display_name": local.filename, "mime_type": "text/markdown"},
        )
        operation = self._client.file_search_stores.import_file(
            file_search_store_name=store_name,
            file_name=uploaded.name,
            config={
                "custom_metadata": [
                    {"key": "article_id", "string_value": str(local.article_id)},
                    {"key": "content_sha256", "string_value": local.content_sha256},
                    {"key": "source_url", "string_value": local.source_url},
                    {
                        "key": "source_updated_at",
                        "string_value": local.source_updated_at,
                    },
                ],
                "chunking_config": CHUNKING_CONFIG,
            },
        )
        operation = self._wait_for_operation(operation, local.filename)

        response = getattr(operation, "response", None)
        document_name = getattr(response, "document_name", None)
        if not document_name:
            remote = self.list_documents().get(local.article_id)
            if remote is not None:
                return remote
            raise RuntimeError(
                f"Gemini import did not return a document name for {local.filename}"
            )

        return RemoteDocument(
            article_id=local.article_id,
            document_name=document_name,
            content_sha256=local.content_sha256,
            source_url=local.source_url,
            source_updated_at=local.source_updated_at,
        )

    def delete(self, remote: RemoteDocument) -> None:
        """Force-delete a replaced document and its chunks from the store."""
        self._client.file_search_stores.documents.delete(
            name=remote.document_name, config={"force": True}
        )

    def _wait_for_operation(self, operation: Any, filename: str) -> Any:
        while not getattr(operation, "done", False):
            time.sleep(self._poll_interval_seconds)
            operation = self._client.operations.get(operation)
        error = getattr(operation, "error", None)
        if error:
            raise RuntimeError(f"Gemini import failed for {filename}: {error}")
        return operation


def _parse_remote_document(item: Any) -> RemoteDocument | None:
    document_name = getattr(item, "name", None)
    metadata = _extract_metadata(getattr(item, "custom_metadata", None))
    try:
        if not isinstance(document_name, str) or not document_name:
            return None
        article_id = int(metadata["article_id"])
        return RemoteDocument(
            article_id=article_id,
            document_name=document_name,
            content_sha256=metadata["content_sha256"],
            source_url=metadata["source_url"],
            source_updated_at=metadata["source_updated_at"],
        )
    except (KeyError, TypeError, ValueError):
        return None


def _extract_metadata(entries: Any) -> dict[str, str]:
    if not entries:
        return {}
    result: dict[str, str] = {}
    for entry in entries:
        if isinstance(entry, dict):
            key = entry.get("key")
            value = entry.get("string_value")
        else:
            key = getattr(entry, "key", None)
            value = getattr(entry, "string_value", None)
        if isinstance(key, str) and isinstance(value, str):
            result[key] = value
    return result
