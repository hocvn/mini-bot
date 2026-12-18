"""One-shot OptiBot support-article ingestion job."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic

from dotenv import load_dotenv
from google import genai

from optibot_ingest.config import Settings
from optibot_ingest.gemini_store import GeminiFileSearchStore
from optibot_ingest.manifest import write_documents
from optibot_ingest.markdown import render_document
from optibot_ingest.models import Article
from optibot_ingest.sync import sync_documents
from optibot_ingest.zendesk import ZendeskClient

LOGGER = logging.getLogger(__name__)


def main() -> int:
    """Fetch, render, synchronize, report, and return an automation-friendly status."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    started_at = monotonic()
    try:
        load_dotenv()
        settings = Settings.from_env()
        articles = _select_articles(
            ZendeskClient(settings.zendesk_base_url).list_articles(),
            settings.max_articles,
        )
        if len(articles) < settings.minimum_article_count:
            LOGGER.error(
                "Scrape found %s articles; need at least %s",
                len(articles),
                settings.minimum_article_count,
            )
            return 2

        local_documents = write_documents(
            [render_document(article) for article in articles],
            settings.article_output_dir,
        )
        store = GeminiFileSearchStore(
            genai.Client(api_key=settings.gemini_api_key),
            settings.gemini_file_search_store_name,
        )
        file_search_store_name = store.ensure_store()
        counts = sync_documents(local_documents, store)
        _write_json(
            settings.report_path,
            {
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "elapsed_seconds": round(monotonic() - started_at, 2),
                "source_article_count": len(articles),
                "file_search_store_name": file_search_store_name,
                "counts": asdict(counts),
            },
        )
        LOGGER.info(
            "store=%s added=%s updated=%s skipped=%s embedded_files=%s embedded_chunks=%s",
            file_search_store_name,
            counts.added,
            counts.updated,
            counts.skipped,
            counts.embedded_files,
            counts.embedded_chunks,
        )
        return 0
    except ValueError as error:
        LOGGER.error("Configuration error: %s", error)
        return 1
    except Exception:
        LOGGER.exception("Ingestion failed")
        return 3


def _select_articles(
    articles: list[Article], max_articles: int | None
) -> list[Article]:
    if max_articles is None or len(articles) <= max_articles:
        return articles
    prioritized = [a for a in articles if "youtube" in a.title.lower()]
    remaining = [a for a in articles if "youtube" not in a.title.lower()]
    return (prioritized + remaining)[:max_articles]


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as file:
        json.dump(payload, file, indent=2, sort_keys=True)
        file.write("\n")
        temporary_path = Path(file.name)
    os.chmod(temporary_path, 0o644)
    os.replace(temporary_path, path)


if __name__ == "__main__":
    raise SystemExit(main())
