from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import main as app

from optibot_ingest.config import Settings
from optibot_ingest.models import Article, SyncCounts


def test_main_writes_last_run_report_and_returns_zero_for_minimum_articles(
    tmp_path: Path, monkeypatch
) -> None:
    """A complete run must leave a machine-readable report for the scheduler."""
    settings = Settings(
        gemini_api_key="test-key",
        gemini_file_search_store_name="fileSearchStores/optibot",
        zendesk_base_url="https://support.optisigns.com",
        article_output_dir=tmp_path / "articles",
        report_path=tmp_path / "last-run.json",
        minimum_article_count=30,
    )
    zendesk = MagicMock()
    zendesk.list_articles.return_value = [MagicMock()] * 30
    store = MagicMock()
    store.ensure_store.return_value = "fileSearchStores/optibot"
    counts = SyncCounts(added=2, updated=1, skipped=27, embedded_files=3, embedded_chunks=4)
    monkeypatch.setattr(app.Settings, "from_env", lambda: settings)
    monkeypatch.setattr(app, "ZendeskClient", MagicMock(return_value=zendesk))
    monkeypatch.setattr(app, "render_document", lambda article: MagicMock())
    monkeypatch.setattr(app, "write_documents", MagicMock(return_value={}))
    monkeypatch.setattr(app, "genai", MagicMock())
    monkeypatch.setattr(app, "GeminiFileSearchStore", MagicMock(return_value=store))
    monkeypatch.setattr(app, "sync_documents", MagicMock(return_value=counts))

    assert app.main() == 0

    report = json.loads(settings.report_path.read_text(encoding="utf-8"))
    assert report["source_article_count"] == 30
    assert report["file_search_store_name"] == "fileSearchStores/optibot"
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
        gemini_api_key="test-key",
        gemini_file_search_store_name="fileSearchStores/optibot",
        zendesk_base_url="https://support.optisigns.com",
        article_output_dir=Path("data/articles"),
        report_path=Path("data/last-run.json"),
        minimum_article_count=30,
    )
    zendesk = MagicMock()
    zendesk.list_articles.return_value = [MagicMock()] * 29
    gemini = MagicMock()
    monkeypatch.setattr(app.Settings, "from_env", lambda: settings)
    monkeypatch.setattr(app, "ZendeskClient", MagicMock(return_value=zendesk))
    monkeypatch.setattr(app, "genai", gemini)

    assert app.main() == 2
    gemini.Client.assert_not_called()


def test_select_articles_caps_count_and_keeps_youtube_articles() -> None:
    """Capping article count must still preserve YouTube help articles."""
    articles = [
        Article(i, f"General {i}", "<p>Body</p>", f"https://example.test/{i}", "2026-01-01T00:00:00Z")
        for i in range(1, 35)
    ] + [
        Article(999, "How to add a YouTube video", "<p>YT</p>", "https://example.test/999", "2026-01-01T00:00:00Z")
    ]

    selected = app._select_articles(articles, max_articles=30)

    assert len(selected) == 30
    assert any(article.id == 999 for article in selected)
