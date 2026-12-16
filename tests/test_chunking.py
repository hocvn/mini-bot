from __future__ import annotations

from optibot_ingest import chunking


class SplitEncoding:
    """Tiny offline tokenizer double for testing chunk arithmetic."""

    @staticmethod
    def encode(text: str) -> list[str]:
        return text.split()


def test_estimate_chunks_accounts_for_overlap(monkeypatch) -> None:
    """A token past the first 800-token window needs a second overlap window."""
    monkeypatch.setattr(chunking.tiktoken, "get_encoding", lambda _: SplitEncoding())

    assert chunking.estimate_chunks("x " * 801) == 2
