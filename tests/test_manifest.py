from __future__ import annotations

import hashlib
import json

from optibot_ingest.manifest import write_documents
from optibot_ingest.models import Document


def test_write_documents_uses_utf8_and_stable_sha256(tmp_path, monkeypatch) -> None:
    """Changing rendered content must produce a deterministic delta key."""
    document = Document(
        article_id=123,
        slug="youtube",
        filename="youtube-123.md",
        content="# YouTube\n\nCafé\n",
        source_url="https://support.optisigns.com/hc/articles/123",
        updated_at="2026-01-01T00:00:00Z",
    )
    monkeypatch.setattr("optibot_ingest.manifest.estimate_chunks", lambda _: 1)

    result = write_documents([document], tmp_path / "articles")

    local = result[123]
    assert local.content_sha256 == hashlib.sha256(document.content.encode()).hexdigest()
    assert local.path.read_text(encoding="utf-8") == document.content
    assert local.expected_chunks == 1
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest == {
        "123": {
            "content_sha256": local.content_sha256,
            "expected_chunks": 1,
            "filename": "youtube-123.md",
            "source_url": document.source_url,
            "source_updated_at": document.updated_at,
        }
    }
