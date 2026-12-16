"""OpenAI-compatible token chunk estimates for run reporting."""

from __future__ import annotations

import math

import tiktoken


def estimate_chunks(
    text: str, max_tokens: int = 800, overlap_tokens: int = 200
) -> int:
    """Estimate static chunks using the configured maximum and overlap."""
    tokens = len(tiktoken.get_encoding("cl100k_base").encode(text))
    if not tokens:
        return 0
    if overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be less than max_tokens")
    return 1 + math.ceil(max(0, tokens - max_tokens) / (max_tokens - overlap_tokens))
