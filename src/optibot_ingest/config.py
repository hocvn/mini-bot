"""Runtime configuration for the one-shot ingestion job."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Validated environment-backed settings used by the ingestion job."""

    openai_api_key: str
    openai_vector_store_id: str | None
    zendesk_base_url: str
    article_output_dir: Path
    report_path: Path
    minimum_article_count: int

    @classmethod
    def from_env(cls) -> "Settings":
        """Load required credentials and safe defaults from environment variables."""
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required")

        minimum_article_count = int(os.getenv("MINIMUM_ARTICLE_COUNT", "30"))
        if minimum_article_count < 1:
            raise ValueError("MINIMUM_ARTICLE_COUNT must be at least 1")

        return cls(
            openai_api_key=api_key,
            openai_vector_store_id=os.getenv("OPENAI_VECTOR_STORE_ID") or None,
            zendesk_base_url=os.getenv(
                "ZENDESK_BASE_URL", "https://support.optisigns.com"
            ).rstrip("/"),
            article_output_dir=Path(os.getenv("ARTICLE_OUTPUT_DIR", "data/articles")),
            report_path=Path(os.getenv("REPORT_PATH", "data/last-run.json")),
            minimum_article_count=minimum_article_count,
        )
