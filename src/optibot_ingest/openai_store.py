"""Minimal OpenAI Vector Store adapter used by the daily job."""

from __future__ import annotations

from typing import Any

from optibot_ingest.models import LocalDocument, RemoteDocument

STATIC_CHUNKING = {
    "type": "static",
    "static": {"max_chunk_size_tokens": 800, "chunk_overlap_tokens": 200},
}


class OpenAIVectorStore:
    """Upload Markdown files and list their vector-store metadata."""

    def __init__(self, client: Any, vector_store_id: str | None = None) -> None:
        self._client = client
        self._vector_store_id = vector_store_id
        self._validated = False

    def ensure_store(self) -> str:
        """Return the configured store or create one once."""
        if self._vector_store_id is None:
            self._vector_store_id = self._client.vector_stores.create(
                name="OptiBot Knowledge Base"
            ).id
        elif not self._validated:
            self._client.vector_stores.retrieve(self._vector_store_id)
        self._validated = True
        return self._vector_store_id

    def list_documents(self) -> dict[int, RemoteDocument]:
        """Return remotely attached files that contain this job's metadata."""
        page = self._client.vector_stores.files.list(self.ensure_store())
        documents: dict[int, RemoteDocument] = {}
        while True:
            for item in page.data:
                attributes = item.attributes or {}
                try:
                    article_id = int(attributes["article_id"])
                    documents[article_id] = RemoteDocument(
                        article_id=article_id,
                        file_id=item.id,
                        content_sha256=attributes["content_sha256"],
                        source_url=attributes["source_url"],
                        source_updated_at=attributes["source_updated_at"],
                    )
                except (KeyError, TypeError, ValueError):
                    continue
            if not page.has_next_page():
                return documents
            page = page.get_next_page()

    def upload(self, local: LocalDocument) -> RemoteDocument:
        """Upload a local Markdown file and attach its delta metadata."""
        with local.path.open("rb") as file:
            uploaded = self._client.files.create(file=file, purpose="assistants")
        self._client.vector_stores.files.create(
            self.ensure_store(),
            file_id=uploaded.id,
            attributes={
                "article_id": str(local.article_id),
                "content_sha256": local.content_sha256,
                "source_url": local.source_url,
                "source_updated_at": local.source_updated_at,
            },
            chunking_strategy=STATIC_CHUNKING,
        )
        return RemoteDocument(
            article_id=local.article_id,
            file_id=uploaded.id,
            content_sha256=local.content_sha256,
            source_url=local.source_url,
            source_updated_at=local.source_updated_at,
        )

    def delete(self, remote: RemoteDocument) -> None:
        """Detach and delete a replaced uploaded file."""
        self._client.vector_stores.files.delete(
            remote.file_id, vector_store_id=self.ensure_store()
        )
        self._client.files.delete(remote.file_id)
