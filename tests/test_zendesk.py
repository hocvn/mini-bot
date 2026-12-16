from __future__ import annotations

import httpx

from optibot_ingest.zendesk import ZendeskClient


def test_list_articles_follows_next_page_and_returns_article_models(
    respx_mock,
) -> None:
    """Dropping a later page must not silently leave articles unindexed."""
    endpoint = "https://support.optisigns.com/api/v2/help_center/articles.json"
    first_page = f"{endpoint}?page=1"
    second_page = f"{endpoint}?page=2"
    respx_mock.get(first_page, params={"page": "1"}).mock(
        return_value=httpx.Response(
            200,
            json={
                "articles": [
                    {
                        "id": 101,
                        "title": "First article",
                        "body": "<p>First body</p>",
                        "html_url": "https://support.optisigns.com/hc/articles/101",
                        "updated_at": "2026-01-01T00:00:00Z",
                    }
                ],
                "next_page": second_page,
            },
        )
    )
    respx_mock.get(second_page, params={"page": "2"}).mock(
        return_value=httpx.Response(
            200,
            json={
                "articles": [
                    {
                        "id": 102,
                        "title": "Second article",
                        "body": "<p>Second body</p>",
                        "html_url": "https://support.optisigns.com/hc/articles/102",
                        "updated_at": "2026-01-02T00:00:00Z",
                    }
                ],
                "next_page": None,
            },
        )
    )

    articles = ZendeskClient("https://support.optisigns.com").list_articles()

    assert [(article.id, article.title) for article in articles] == [
        (101, "First article"),
        (102, "Second article"),
    ]


def test_list_articles_skips_article_without_body_or_url(respx_mock, caplog) -> None:
    """Malformed source records must not produce unusable Markdown files."""
    endpoint = "https://support.optisigns.com/api/v2/help_center/articles.json"
    respx_mock.get(endpoint).mock(
        return_value=httpx.Response(
            200,
            json={
                "articles": [
                    {
                        "id": 201,
                        "title": "Useful article",
                        "body": "<p>Useful</p>",
                        "html_url": "https://support.optisigns.com/hc/articles/201",
                        "updated_at": "2026-01-01T00:00:00Z",
                    },
                    {
                        "id": 202,
                        "title": "Broken article",
                        "body": "",
                        "html_url": "",
                        "updated_at": "2026-01-01T00:00:00Z",
                    },
                ],
                "next_page": None,
            },
        )
    )

    articles = ZendeskClient("https://support.optisigns.com").list_articles()

    assert [article.id for article in articles] == [201]
    assert "Skipping unusable Zendesk article 202" in caplog.text
