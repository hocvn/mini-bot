from __future__ import annotations

import pytest

from optibot_ingest.config import Settings


def test_from_env_requires_gemini_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Removing the credential must prevent accidental unauthenticated runs."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        Settings.from_env()


def test_from_env_uses_required_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """A minimal local configuration uses the required scrape safety floor."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    settings = Settings.from_env()

    assert settings.minimum_article_count == 30
    assert settings.zendesk_base_url == "https://support.optisigns.com"
    assert settings.max_articles is None


def test_from_env_parses_max_articles(monkeypatch: pytest.MonkeyPatch) -> None:
    """Optional MAX_ARTICLES caps the ingested article count when configured."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("MAX_ARTICLES", "50")

    assert Settings.from_env().max_articles == 50
