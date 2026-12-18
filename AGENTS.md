# Repository Guidelines

## Project Structure & Module Organization

This is a Python ingestion job. Keep code in `src/optibot_ingest/`, with one concern per module: Zendesk fetching (`zendesk.py`), Markdown conversion (`markdown.py`), manifests/chunking, OpenAI access, and delta synchronization. Keep the one-shot entry point in `main.py`.

Place tests in `tests/` with paths and names that mirror the code under test, for example `src/optibot_ingest/sync.py` and `tests/test_sync.py`. Generated Markdown, manifests, and run reports belong under `data/` and must not be committed. Store delivery evidence such as screenshots in `docs/evidence/`; implementation plans live in `docs/superpowers/plans/`.

## Build, Test, and Development Commands

Use Python 3.12 and install the project’s declared dependencies before running commands.

```powershell
pytest -q                         # Run the complete unit suite
pytest tests/test_sync.py -v       # Run one focused module test file
python main.py                     # Fetch, render, and synchronize once
docker build -t mini-bot-ingest .  # Build the one-shot job image
docker run --rm -e OPENAI_API_KEY=... mini-bot-ingest
```

The final command must run once and exit; it is the same contract used by the daily scheduler. Do not invoke production uploads in tests—mock the OpenAI and Zendesk HTTP boundaries.

## Coding Style & Naming Conventions

Use four-space indentation, type hints on public functions, `snake_case` for functions/modules/variables, and `PascalCase` for classes and dataclasses. Keep I/O adapters small and isolate orchestration in `main.py` or `sync.py`. Prefer dataclasses such as `Article` and `SyncCounts` over untyped dictionaries. Use the configured formatter and linter once added.

## Testing Guidelines

Write the failing pytest case before implementation. Name tests `test_<behavior>` and verify outcomes, not implementation details. Cover Zendesk pagination, unsafe or incomplete article data, Markdown cleanup, stable SHA-256 hashes, added/updated/skipped classification, and upload-before-delete safety. Run `pytest -q` before requesting review.

## Commits & Pull Requests

The repository has no prior commits; use concise imperative subjects: `bootstrap ingestion project`, `fetch paginated Zendesk articles`, or `add dockerized daily ingestion job`. Keep each commit focused and independently testable.

Pull requests should state the requirement addressed, list verification commands and results, link any issue or plan task, and include the required Playground-answer screenshot or job-log link when relevant. Never commit `.env`, API keys, generated article files, or private run data.

## Configuration & Security

Copy `.env.sample` to `.env` for local work. Read `OPENAI_API_KEY` and vector-store identifiers only from environment variables or CI secrets. Treat article HTML as untrusted input: sanitize it before Markdown conversion and avoid logging credentials or full request headers.

## Agent Workflow

Do not create or delegate work to subagents. Complete repository tasks directly in the active agent session to conserve tokens and keep implementation context together.

Implement only one planned task per turn. After completing that task and reporting its verification, stop rather than continuing into the next task.
