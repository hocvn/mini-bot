"""Public Zendesk Help Center API client."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from optibot_ingest.models import Article

LOGGER = logging.getLogger(__name__)


class ZendeskClient:
    """Fetch usable articles from every page of a public Help Center."""

    def __init__(
        self, base_url: str, client: httpx.Client | None = None, timeout: float = 20.0
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=timeout, follow_redirects=True)

    def list_articles(self) -> list[Article]:
        """Return each valid article once, following Zendesk pagination links."""
        url: str | None = (
            f"{self._base_url}/api/v2/help_center/articles.json?page=1"
        )
        articles: list[Article] = []
        seen_ids: set[int] = set()

        while url:
            response = self._client.get(url)
            response.raise_for_status()
            payload: dict[str, Any] = response.json()

            for record in payload.get("articles", []):
                article = self._parse_article(record)
                if article is None or article.id in seen_ids:
                    continue
                seen_ids.add(article.id)
                articles.append(article)

            url = payload.get("next_page")

        return articles

    @staticmethod
    def _parse_article(record: object) -> Article | None:
        if not isinstance(record, dict):
            LOGGER.warning("Skipping malformed Zendesk article record")
            return None

        article_id = record.get("id")
        title = record.get("title")
        body_html = record.get("body")
        html_url = record.get("html_url")
        updated_at = record.get("updated_at")

        if not all(
            isinstance(value, str) and value.strip()
            for value in (title, body_html, html_url, updated_at)
        ) or not isinstance(article_id, int):
            LOGGER.warning("Skipping unusable Zendesk article %s", article_id)
            return None

        return Article(
            id=article_id,
            title=title,
            body_html=body_html,
            html_url=html_url,
            updated_at=updated_at,
        )
