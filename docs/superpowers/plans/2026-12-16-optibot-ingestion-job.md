# Mini Bot Ingestion Job Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Dockerized daily Python job that converts at least 30 OptiSigns Zendesk articles to clean Markdown and incrementally loads them into an OpenAI vector store for the Bot assistant.

**Architecture:** The job fetches public Zendesk articles, normalizes article HTML into Markdown files, and produces a deterministic manifest keyed by Zendesk article ID and SHA-256 content hash. An OpenAI adapter lists vector-store files and their attributes, then uploads new content, replaces changed content, and skips unchanged content; `main.py` coordinates the run and writes a machine-readable last-run report. The hosted scheduler runs the same Docker command once a day, while the OpenAI Playground Assistant is configured manually against the resulting vector store.

**Tech Stack:** Python 3.12, OpenAI Python SDK, `httpx`, BeautifulSoup 4, `markdownify`, `tiktoken`, `pytest`, Docker, GitHub Actions scheduled workflow.

**Spec:** `requirements.md`

## Global Constraints

- Keep the deliverable within the intended ~8 focused-hour scope; prioritize the mandatory scraping, API vector-store upload, and daily delta job.
- Pull at least 30 articles from `support.optisigns.com` and save each as Markdown with a stable slug-based name.
- Remove navigation and ads while preserving article headings, code blocks, and links in converted Markdown.
- The assistant itself is created in the OpenAI Playground; its system prompt must be the requirement's verbatim prompt and it may only answer using uploaded documents.
- Use the API, never drag-and-drop, to create/use an OpenAI vector store and upload Markdown files.
- Log embedded file and chunk counts, and daily added, updated, and skipped counts.
- `docker run -e OPENAI_API_KEY=... <image>` runs `main.py` once and exits with status 0 on success.
- Do not commit keys; provide `.env.sample` and use environment variables.
- Keep the README to one page, including local setup, a job-log link, and an Assistant screenshot.

## Review Focus

- A Zendesk pagination response contains more than 30 articles: fetch every page rather than silently stopping at the first page.
- An article has missing HTML, a missing `html_url`, or an unsafe/duplicate slug: skip it with a warning or generate a unique ID-suffixed filename without corrupting the manifest.
- Article HTML includes navigation, scripts, style elements, or ad-like containers: they must not appear in Markdown while preformatted code remains fenced.
- A document has no textual change but a newer source timestamp: hash equality must still produce `skipped`, avoiding an unnecessary vector-store replacement.
- A previous vector-store entry exists for a changed article: delete/detach the old vector-store file only after the replacement upload succeeds, so an API failure does not leave the article absent.

## Planned File Structure

```text
.
├── .env.sample                         # Required environment-variable template
├── .gitignore                          # Excludes secrets, generated Markdown, reports, and caches
├── Dockerfile                          # One-shot, non-root Python container entry point
├── README.md                           # One-page handoff and evidence links/screenshots
├── pyproject.toml                      # Runtime/test dependencies and pytest configuration
├── main.py                             # CLI composition root; emits final structured run report
├── src/bot_ingest/
│   ├── __init__.py
│   ├── config.py                       # Environment validation and immutable Settings
│   ├── models.py                       # Article, Document, RemoteDocument, SyncCounts, RunReport
│   ├── zendesk.py                      # Paginated Zendesk API client
│   ├── markdown.py                     # HTML cleanup, Markdown conversion, slug/file rendering
│   ├── manifest.py                     # Stable hashes and local document manifest I/O
│   ├── chunking.py                     # Token-based expected-chunk count for run logs
│   ├── openai_store.py                 # Vector-store creation, listing, upload, and replacement
│   └── sync.py                         # Delta classification and safe synchronization orchestration
├── tests/
│   ├── conftest.py                     # Fixtures for Zendesk payloads and temporary output roots
│   ├── test_config.py
│   ├── test_zendesk.py
│   ├── test_markdown.py
│   ├── test_manifest.py
│   ├── test_chunking.py
│   ├── test_openai_store.py
│   ├── test_sync.py
│   └── test_main.py
└── .github/workflows/daily-ingest.yml  # Daily manual-or-scheduled Docker job and report artifact
```

### Task 1: Bootstrap the runnable Python project

**Files:**

- Create: `.gitignore`, `.env.sample`, `pyproject.toml`, `src/bot_ingest/__init__.py`, `src/bot_ingest/config.py`, `tests/test_config.py`

**Interfaces:**

- Produces: `Settings.from_env() -> Settings`, where `Settings` exposes `openai_api_key`, `openai_vector_store_id`, `zendesk_base_url`, `article_output_dir`, `report_path`, and `minimum_article_count`.

- [ ] **Step 1: Write failing configuration tests**

```python
def test_from_env_requires_openai_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        Settings.from_env()

def test_from_env_uses_required_defaults(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    assert Settings.from_env().minimum_article_count == 30
```

- [ ] **Step 2: Run the configuration tests to verify they fail**

Run: `pytest tests/test_config.py -v`

Expected: FAIL because `Settings` does not exist.

- [ ] **Step 3: Add the project metadata and `Settings.from_env() -> Settings`**

Declare Python 3.12 and production dependencies `openai`, `httpx`, `beautifulsoup4`, `markdownify`, and `tiktoken`; add `pytest`, `respx`, and `pytest-cov` as test dependencies. Require `OPENAI_API_KEY`, default `ZENDESK_BASE_URL` to `https://support.optisigns.com`, default minimum articles to 30, and document every variable in `.env.sample`.

- [ ] **Step 4: Exclude generated and sensitive paths**

Add `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `data/articles/`, `data/manifest.json`, and `data/last-run.json` to `.gitignore`.

- [ ] **Step 5: Run tests and package checks**

Run: `pytest tests/test_config.py -v`

Expected: PASS.

Run: `python -m compileall src`

Expected: exit code 0.

- [ ] **Step 6: Commit**

```bash
git add .gitignore .env.sample pyproject.toml src/bot_ingest tests/test_config.py
git commit -m "bootstrap ingestion project"
```

### Task 2: Fetch complete Zendesk article records

**Files:**

- Create: `src/bot_ingest/models.py`, `src/bot_ingest/zendesk.py`, `tests/conftest.py`, `tests/test_zendesk.py`

**Interfaces:**

- Consumes: `Settings.zendesk_base_url`.
- Produces: `ZendeskClient.list_articles() -> list[Article]`; `Article(id: int, title: str, body_html: str, html_url: str, updated_at: str)`.

- [ ] **Step 1: Write failing pagination and malformed-record tests**

```python
def test_list_articles_follows_next_page_and_returns_article_models(respx_mock):
    # Mock two /api/v2/help_center/articles.json pages and assert two Article values.

def test_list_articles_skips_article_without_body_or_url(respx_mock, caplog):
    # Assert the valid record remains and the invalid record produces a warning.
```

- [ ] **Step 2: Run Zendesk tests to verify they fail**

Run: `pytest tests/test_zendesk.py -v`

Expected: FAIL because the client is not implemented.

- [ ] **Step 3: Implement `ZendeskClient.list_articles() -> list[Article]`**

Request the public Help Center API at `/api/v2/help_center/articles.json`, follow its absolute `next_page` URLs until null, use a finite timeout and `raise_for_status()`, and model only usable article records. Deduplicate repeated article IDs across pages.

- [ ] **Step 4: Run the Zendesk tests**

Run: `pytest tests/test_zendesk.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/bot_ingest/models.py src/bot_ingest/zendesk.py tests/conftest.py tests/test_zendesk.py
git commit -m "fetch paginated Zendesk articles"
```

### Task 3: Produce clean, attributable Markdown documents

**Files:**

- Create: `src/bot_ingest/markdown.py`, `tests/test_markdown.py`

**Interfaces:**

- Consumes: `Article` from Task 2.
- Produces: `render_document(article: Article) -> Document`; `Document(article_id: int, slug: str, filename: str, content: str, source_url: str, updated_at: str)`.

- [ ] **Step 1: Write failing conversion tests**

````python
def test_render_document_removes_navigation_and_preserves_heading_code_and_link():
    document = render_document(article_with_nav_code_and_relative_link)
    assert "Navigation" not in document.content
    assert "# Add a YouTube Video" in document.content
    assert "```" in document.content
    assert "[guide]" in document.content

def test_render_document_adds_citation_and_unique_id_suffixed_filename():
    document = render_document(article)
    assert "Article URL: https://support.optisigns.com/hc/" in document.content
    assert document.filename.endswith("-123.md")
````

- [ ] **Step 2: Run Markdown tests to verify they fail**

Run: `pytest tests/test_markdown.py -v`

Expected: FAIL because `render_document` does not exist.

- [ ] **Step 3: Implement `render_document(article: Article) -> Document`**

Parse HTML with BeautifulSoup; remove `nav`, `header`, `footer`, `aside`, `script`, `style`, and elements matching ad/navigation class or ID tokens. Convert the remaining article body with `markdownify` configured to retain fenced code blocks. Resolve relative links against `article.html_url`, prepend the title, and append exactly `Article URL: <article.html_url>` on its own line. Slugify the title and append the numeric article ID to prevent collisions.

- [ ] **Step 4: Run Markdown tests**

Run: `pytest tests/test_markdown.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/bot_ingest/markdown.py tests/test_markdown.py
git commit -m "convert support articles to clean markdown"
```

### Task 4: Write a deterministic manifest and chunk estimates

**Files:**

- Create: `src/bot_ingest/manifest.py`, `src/bot_ingest/chunking.py`, `tests/test_manifest.py`, `tests/test_chunking.py`

**Interfaces:**

- Consumes: `Document` from Task 3.
- Produces: `write_documents(documents: list[Document], output_dir: Path) -> dict[int, LocalDocument]`; `LocalDocument` includes `content_sha256`, `path`, and `expected_chunks`; `estimate_chunks(text: str, max_tokens: int = 800, overlap_tokens: int = 200) -> int`.

- [ ] **Step 1: Write failing manifest and chunking tests**

```python
def test_write_documents_uses_utf8_and_stable_sha256(tmp_path):
    result = write_documents([document], tmp_path)
    assert result[document.article_id].content_sha256 == hashlib.sha256(document.content.encode()).hexdigest()

def test_estimate_chunks_accounts_for_overlap():
    assert estimate_chunks(text_with_801_tokens) == 2
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pytest tests/test_manifest.py tests/test_chunking.py -v`

Expected: FAIL because the functions do not exist.

- [ ] **Step 3: Implement document output, manifest serialization, and `estimate_chunks`**

Write UTF-8 Markdown atomically under `data/articles/`; build a sorted JSON manifest keyed by article ID with filename, URL, updated timestamp, SHA-256, and expected chunks. Use the `cl100k_base` tokenizer and the same 800-token maximum/200-token overlap requested from the OpenAI vector-store static chunking configuration.

- [ ] **Step 4: Run the tests**

Run: `pytest tests/test_manifest.py tests/test_chunking.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/bot_ingest/manifest.py src/bot_ingest/chunking.py tests/test_manifest.py tests/test_chunking.py
git commit -m "persist article manifest and chunk counts"
```

### Task 5: Implement API-only OpenAI vector-store operations

**Files:**

- Create: `src/bot_ingest/openai_store.py`, `tests/test_openai_store.py`

**Interfaces:**

- Consumes: `LocalDocument` from Task 4 and `Settings.openai_api_key`, `Settings.openai_vector_store_id`.
- Produces: `OpenAIVectorStore.ensure_store() -> str`; `OpenAIVectorStore.list_documents() -> dict[int, RemoteDocument]`; `OpenAIVectorStore.upload(local: LocalDocument) -> RemoteDocument`; `OpenAIVectorStore.delete(remote: RemoteDocument) -> None`.

- [ ] **Step 1: Write failing SDK-boundary tests**

```python
def test_upload_creates_file_then_attaches_with_article_attributes(fake_openai_client, local_document):
    remote = store.upload(local_document)
    assert fake_openai_client.vector_stores.files.create.call_args.kwargs["attributes"]["content_sha256"] == local_document.content_sha256

def test_list_documents_maps_paged_vector_store_files_by_article_id(fake_openai_client):
    assert store.list_documents()[123].article_id == 123
```

- [ ] **Step 2: Run OpenAI adapter tests to verify they fail**

Run: `pytest tests/test_openai_store.py -v`

Expected: FAIL because `OpenAIVectorStore` does not exist.

- [ ] **Step 3: Implement the OpenAI SDK adapter**

Create a named vector store only when no `OPENAI_VECTOR_STORE_ID` is configured; otherwise validate and reuse the configured store. Upload each Markdown file through the Files API, then attach it through the Vector Store Files API with static chunking (`max_chunk_size_tokens=800`, `chunk_overlap_tokens=200`) and attributes for `article_id`, `content_sha256`, `source_url`, and `source_updated_at`. Paginate every vector-store file listing, convert attributes to `RemoteDocument`, and delete a remote vector-store file plus its underlying uploaded file when asked.

- [ ] **Step 4: Run OpenAI adapter tests**

Run: `pytest tests/test_openai_store.py -v`

Expected: PASS with no network calls.

- [ ] **Step 5: Commit**

```bash
git add src/bot_ingest/openai_store.py tests/test_openai_store.py
git commit -m "upload markdown through OpenAI vector store API"
```

### Task 6: Synchronize only added and changed articles safely

**Files:**

- Create: `src/bot_ingest/sync.py`, `tests/test_sync.py`

**Interfaces:**

- Consumes: local documents from Task 4 and `OpenAIVectorStore` from Task 5.
- Produces: `sync_documents(local: dict[int, LocalDocument], store: OpenAIVectorStore) -> SyncCounts`; `SyncCounts(added: int, updated: int, skipped: int, embedded_files: int, embedded_chunks: int)`.

- [ ] **Step 1: Write failing delta-classification and replacement-safety tests**

```python
def test_sync_counts_new_changed_and_hash_equal_documents(fake_store, local_documents):
    counts = sync_documents(local_documents, fake_store)
    assert (counts.added, counts.updated, counts.skipped) == (1, 1, 1)

def test_sync_does_not_delete_changed_remote_document_when_upload_fails(fake_store, changed_local):
    with pytest.raises(OpenAIError):
        sync_documents({changed_local.article_id: changed_local}, fake_store)
    fake_store.delete.assert_not_called()
```

- [ ] **Step 2: Run sync tests to verify they fail**

Run: `pytest tests/test_sync.py -v`

Expected: FAIL because `sync_documents` does not exist.

- [ ] **Step 3: Implement `sync_documents`**

Compare article IDs and content SHA-256 values. Upload missing documents as `added`; count matching hashes as `skipped` even when the source timestamp changes; for changed documents, upload and confirm the replacement first, then delete the former remote document. Sum expected chunks and successful uploads into the embed log counts. Do not delete remote articles absent from a partial scrape.

- [ ] **Step 4: Run sync tests**

Run: `pytest tests/test_sync.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/bot_ingest/sync.py tests/test_sync.py
git commit -m "synchronize only changed support articles"
```

### Task 7: Compose a one-shot CLI, Docker image, and daily scheduler

**Files:**

- Create: `main.py`, `Dockerfile`, `.github/workflows/daily-ingest.yml`, `tests/test_main.py`

**Interfaces:**

- Consumes: `Settings.from_env`, `ZendeskClient.list_articles`, `render_document`, `write_documents`, and `sync_documents`.
- Produces: `main() -> int` and `data/last-run.json` with UTC timestamp, vector-store ID, source article count, and `SyncCounts`.

- [ ] **Step 1: Write failing orchestration tests**

```python
def test_main_writes_last_run_report_and_returns_zero_for_at_least_30_articles(tmp_path, monkeypatch):
    assert main() == 0
    assert json.loads((tmp_path / "last-run.json").read_text())["counts"]["added"] >= 0

def test_main_returns_nonzero_when_fewer_than_minimum_articles(monkeypatch):
    assert main() == 2
```

- [ ] **Step 2: Run CLI tests to verify they fail**

Run: `pytest tests/test_main.py -v`

Expected: FAIL because `main.py` does not exist.

- [ ] **Step 3: Implement `main() -> int` and report emission**

Configure stdout logging, fetch and render all articles, reject a scrape below `minimum_article_count` before altering the vector store, write generated Markdown and manifest, run synchronization, then atomically write `last-run.json`. Log `added`, `updated`, `skipped`, embedded files, expected chunks, elapsed seconds, and vector-store ID. Return 0 only for a completed run and a distinct nonzero code for configuration, scrape-quality, and unexpected errors.

- [ ] **Step 4: Add the Docker and scheduling contract**

Build from `python:3.12-slim`, install the project dependencies, copy only needed source, run as a non-root user, and use `CMD ["python", "main.py"]`. Create a GitHub Actions workflow that runs daily via cron and manually via `workflow_dispatch`, builds/runs the Docker image with `OPENAI_API_KEY` and `OPENAI_VECTOR_STORE_ID` from secrets, and uploads `data/last-run.json` as a named artifact. Add a repository Actions-run URL placeholder to the README for the public last-run evidence.

- [ ] **Step 5: Run the unit suite and a container smoke test**

Run: `pytest -q`

Expected: PASS.

Run: `docker build -t mini-bot-ingest .`

Expected: image builds successfully.

Run: `docker run --rm -e OPENAI_API_KEY=invalid -e OPENAI_VECTOR_STORE_ID=vs_test mini-bot-ingest`

Expected: configuration reaches the API boundary, logs a controlled failure, and exits nonzero without creating files outside `/app/data`.

- [ ] **Step 6: Commit**

```bash
git add main.py Dockerfile .github/workflows/daily-ingest.yml tests/test_main.py
git commit -m "add dockerized daily ingestion job"
```

### Task 8: Create the concise handoff and configure the Playground Assistant

**Files:**

- Create: `README.md`, `docs/evidence/assistant-youtube-answer.png`

**Interfaces:**

- Consumes: the vector-store ID reported by Task 7 and the manually configured OpenAI Playground Assistant.
- Produces: one-page setup/deployment/evidence documentation.

- [ ] **Step 1: Draft the README acceptance checklist**

Include: prerequisites; `cp .env.sample .env`; local and Docker commands; vector-store ID behavior; static chunking parameters; the exact added/updated/skipped and chunk logs; GitHub Actions daily-run/log link placeholder; and the screenshot link. Keep prose within one printed page by using short sections and code blocks only for commands.

- [ ] **Step 2: Configure and verify the OpenAI Playground Assistant manually**

Create an Assistant named `OptiBot`; attach the vector store produced by the API job; set exactly this system prompt:

```text
You are OptiBot, the customer-support bot for OptiSigns.com.

- Tone: helpful, factual, concise.
- Only answer using the uploaded docs.
- Max 5 bullet points; else link to the doc.
- Cite up to 3 "Article URL:" lines per reply.
```

Ask “How do I add a YouTube video?” and confirm the response answers from the loaded documentation and cites Article URL lines.

- [ ] **Step 3: Save evidence and link it**

Capture the Playground answer as `docs/evidence/assistant-youtube-answer.png`, replace the GitHub Actions placeholder with the actual public run/log URL after the first deployment, and reference both in the README.

- [ ] **Step 4: Verify deliverable quality**

Run: `pytest -q`

Expected: PASS.

Run: `docker run --rm -e OPENAI_API_KEY="$OPENAI_API_KEY" -e OPENAI_VECTOR_STORE_ID="$OPENAI_VECTOR_STORE_ID" mini-bot-ingest`

Expected: exit code 0; logs show at least 30 source articles and added/updated/skipped plus file/chunk counts.

- [ ] **Step 5: Commit**

```bash
git add README.md docs/evidence/assistant-youtube-answer.png
git commit -m "document Bot delivery and evidence"
```

## Self-Review

### Spec coverage

- Warm-up account creation and direct Bot experience are manual prerequisites; Task 8 records the required Playground verification.
- Article scraping, clean Markdown, file naming, link/code/headings preservation: Tasks 2–4.
- API-only vector-store upload, configurable chunking, and file/chunk logging: Tasks 4–6.
- Mandatory Playground Assistant configuration and exact prompt: Task 8.
- Daily re-scrape, change detection, delta upload, Docker, and logs artifact: Tasks 6–7.
- `.env.sample`, README, screenshot, clear commits, and repository-name warning: Tasks 1, 7, and 8.

### Consistency and risk checks

- `Article`, `Document`, and `LocalDocument` move in one direction through Tasks 2–6; each exact producer/consumer boundary is listed above.
- The review-focus cases are exercised in Tasks 2, 3, and 6.
- The plan deliberately does not automate trial-account creation or Playground interaction: the brief requires a human UI step there, while upload is explicitly automated by API.
- GitHub Actions is chosen as the public daily scheduler because it is low-overhead for an eight-hour test; its run and artifact URLs satisfy the log-evidence deliverable once a repository is published.
