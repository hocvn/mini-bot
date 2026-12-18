# Mini Bot Ingestion

Daily job that converts public OptiSigns support articles into clean Markdown and incrementally loads them into a Gemini File Search store for an OptiBot assistant in Google AI Studio.

## Run locally

Use Python 3.12, then configure credentials:

```powershell
Copy-Item .env.sample .env
python -m pip install -e ".[dev]"
python main.py
```

`GEMINI_API_KEY` is required. Leave `GEMINI_FILE_SEARCH_STORE_NAME` blank for the first run to create a store; save the logged `fileSearchStores/...` name in `.env` for later delta runs. The job requires at least 30 source articles, writes Markdown to `data/articles/`, and records source hashes in `data/manifest.json`.

## Docker

```powershell
docker build -t mini-bot-ingest .
docker run --rm -e GEMINI_API_KEY=... -e GEMINI_FILE_SEARCH_STORE_NAME=... mini-bot-ingest
```

The command runs once and exits. Documents use Gemini File Search whitespace chunking (500 tokens per chunk, 50-token overlap) alongside `cl100k_base` chunk estimates in run logs. Logs report `added`, `updated`, `skipped`, embedded files, and expected chunks; `data/last-run.json` stores the latest successful run.

## Daily job and evidence

GitHub Actions runs `.github/workflows/daily-ingest.yml` daily at 02:00 UTC and uploads `last-run.json` as the `last-run-report` artifact.

- Latest run logs & artifact: https://github.com/hocvn/mini-bot/actions/runs/50253436013

Configure your Google AI Studio / Gemini assistant named `OptiBot` against the job-created File Search store and use this system prompt:

```text
You are OptiBot, the customer-support bot for OptiSigns.com.

- Tone: helpful, factual, concise.
- Only answer using the uploaded docs.
- Max 5 bullet points; else link to the doc.
- Cite up to 3 "Article URL:" lines per reply.
```

Test with “How do I add a YouTube video?” (via Google AI Studio or `python demo_chat.py`) and see the cited response screenshot at `docs/evidence/assistant-youtube-answer.png`:

![OptiBot YouTube Answer](docs/evidence/assistant-youtube-answer.png)
