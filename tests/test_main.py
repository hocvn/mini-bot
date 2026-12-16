from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import main as app

from optibot_ingest.config import Settings
from optibot_ingest.models import SyncCounts


def test_main_writes_last_run_report_and_returns_zero_for_minimum_articles(
    tmp_path: Path, monkeypatch
) -> None:
    """A complete run must leave a machine-readable report for the scheduler."""
    settings = Settings(
        openai_api_key="test-key",
        openai_vector_store_id="vs_123",
        zendesk_base_url="https://support.optisigns.com",
        article_output_dir=tmp_path / "articles",
        report_path=tmp_path / "last-run.json",
        minimum_article_count=30,
    )
    zendesk = MagicMock()
    zendesk.list_articles.return_value = [MagicMock()] * 30
    store = MagicMock()
    store.ensure_store.return_value = "vs_123"
    counts = SyncCounts(added=2, updated=1, skipped=27, embedded_files=3, embedded_chunks=4)
    monkeypatch.setattr(app.Settings, "from_env", lambda: settings)
    monkeypatch.setattr(app, "ZendeskClient", MagicMock(return_value=zendesk))
    monkeypatch.setattr(app, "render_document", lambda article: MagicMock())
    monkeypatch.setattr(app, "write_documents", MagicMock(return_value={}))
    monkeypatch.setattr(app, "OpenAI", MagicMock())
    monkeypatch.setattr(app, "OpenAIVectorStore", MagicMock(return_value=store))
    monkeypatch.setattr(app, "sync_documents", MagicMock(return_value=counts))

    assert app.main() == 0

    report = json.loads(settings.report_path.read_text(encoding="utf-8"))
    assert report["source_article_count"] == 30
    assert report["vector_store_id"] == "vs_123"
    assert report["counts"] == {
        "added": 2,
        "updated": 1,
        "skipped": 27,
        "embedded_files": 3,
        "embedded_chunks": 4,
    }


def test_main_returns_nonzero_when_fewer_than_minimum_articles(monkeypatch) -> None:
    """A partial scrape must not alter the vector store."""
    settings = Settings(
        openai_api_key="test-key",
        openai_vector_store_id="vs_123",
        zendesk_base_url="https://support.optisigns.com",
        article_output_dir=Path("data/articles"),
        report_path=Path("data/last-run.json"),
        minimum_article_count=30,
    )
    zendesk = MagicMock()
    zendesk.list_articles.return_value = [MagicMock()] * 29
    openai = MagicMock()
    monkeypatch.setattr(app.Settings, "from_env", lambda: settings)
    monkeypatch.setattr(app, "ZendeskClient", MagicMock(return_value=zendesk))
    monkeypatch.setattr(app, "OpenAI", openai)

    assert app.main() == 2
    openai.assert_not_called()
