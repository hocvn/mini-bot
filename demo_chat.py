"""Minimal local web UI for testing OptiBot against the Gemini File Search store."""

from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dotenv import load_dotenv
from google import genai
from google.genai import types

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.

- Tone: helpful, factual, concise.
- Only answer using the uploaded docs.
- Max 5 bullet points; else link to the doc.
- Cite up to 3 "Article URL:" lines per reply."""

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

HTML_PAGE = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OptiBot — Gemini File Search Demo</title>
  <style>
    :root { color-scheme: light; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: #f4f6f8; color: #111827; display: flex; justify-content: center; padding: 24px; }
    .app { width: 100%; max-width: 780px; background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; box-shadow: 0 4px 18px rgba(0,0,0,0.06); overflow: hidden; display: flex; flex-direction: column; min-height: 82vh; }
    header { padding: 16px 20px; border-bottom: 1px solid #e5e7eb; background: #0f172a; color: #fff; }
    header h1 { margin: 0; font-size: 18px; }
    header p { margin: 4px 0 0; font-size: 12px; color: #cbd5e1; word-break: break-all; }
    .messages { flex: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; }
    .msg { max-width: 85%; padding: 12px 14px; border-radius: 10px; line-height: 1.5; white-space: pre-wrap; font-size: 14px; }
    .user { align-self: flex-end; background: #2563eb; color: #fff; }
    .bot { align-self: flex-start; background: #f1f5f9; color: #0f172a; border: 1px solid #e2e8f0; }
    .bot a { color: #1d4ed8; }
    .quick { padding: 10px 20px 0; display: flex; gap: 8px; flex-wrap: wrap; }
    .quick button { background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; border-radius: 999px; padding: 6px 12px; font-size: 12px; cursor: pointer; }
    form { display: flex; gap: 10px; padding: 14px 20px 20px; border-top: 1px solid #e5e7eb; margin-top: 10px; }
    input { flex: 1; padding: 10px 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 14px; }
    button[type="submit"] { padding: 10px 18px; background: #2563eb; color: #fff; border: 0; border-radius: 8px; font-weight: 600; cursor: pointer; }
    button:disabled { opacity: 0.6; cursor: wait; }
  </style>
</head>
<body>
  <div class="app">
    <header>
      <h1>OptiBot (Gemini File Search)</h1>
      <p id="store">Store: __STORE_NAME__</p>
    </header>
    <div class="messages" id="messages">
      <div class="msg bot">Ask a question about OptiSigns support docs (e.g. "How do I add a YouTube video?").</div>
    </div>
    <div class="quick">
      <button type="button" onclick="askPreset('How do I add a YouTube video?')">How do I add a YouTube video?</button>
    </div>
    <form id="chatForm">
      <input id="question" type="text" placeholder="Type your question..." autocomplete="off" required />
      <button id="sendBtn" type="submit">Send</button>
    </form>
  </div>
  <script>
    const messages = document.getElementById('messages');
    const form = document.getElementById('chatForm');
    const input = document.getElementById('question');
    const sendBtn = document.getElementById('sendBtn');

    function appendMessage(text, cls) {
      const div = document.createElement('div');
      div.className = 'msg ' + cls;
      if (cls === 'bot') {
        const escaped = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
        div.innerHTML = escaped.replace(/(https?:\/\/[^\s]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
      } else {
        div.textContent = text;
      }
      messages.appendChild(div);
      messages.scrollTop = messages.scrollHeight;
      return div;
    }

    async function sendQuestion(q) {
      appendMessage(q, 'user');
      const pending = appendMessage('Searching OptiSigns docs...', 'bot');
      sendBtn.disabled = true;
      try {
        const res = await fetch('/api/ask', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: q }),
        });
        const data = await res.json();
        pending.innerHTML = '';
        if (!res.ok) {
          pending.textContent = 'Error: ' + (data.error || res.statusText);
        } else {
          const escaped = data.answer.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
          pending.innerHTML = escaped.replace(/(https?:\/\/[^\s]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
        }
      } catch (err) {
        pending.textContent = 'Request failed: ' + err;
      } finally {
        sendBtn.disabled = false;
      }
    }

    function askPreset(q) {
      input.value = q;
      form.dispatchEvent(new Event('submit'));
    }

    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const q = input.value.trim();
      if (!q) return;
      input.value = '';
      sendQuestion(q);
    });
  </script>
</body>
</html>
"""


def ask_optibot(client: genai.Client, store_name: str, question: str) -> str:
    """Query Gemini with the verbatim OptiBot system prompt and File Search store."""
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[
                types.Tool(
                    file_search=types.FileSearch(file_search_store_names=[store_name])
                )
            ],
        ),
    )
    return response.text or "(No answer returned)"


def main() -> None:
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    store_name = os.getenv("GEMINI_FILE_SEARCH_STORE_NAME")
    if not api_key or not store_name:
        raise SystemExit(
            "GEMINI_API_KEY and GEMINI_FILE_SEARCH_STORE_NAME must be set in .env"
        )

    client = genai.Client(api_key=api_key)
    page_bytes = HTML_PAGE.replace("__STORE_NAME__", store_name).encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page_bytes)))
            self.end_headers()
            self.wfile.write(page_bytes)

        def do_POST(self) -> None:
            if self.path != "/api/ask":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            question = str(body.get("question", "")).strip()
            if not question:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Empty question"})
                return
            try:
                answer = ask_optibot(client, store_name, question)
                self._send_json(HTTPStatus.OK, {"answer": answer})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})

        def _send_json(self, status: HTTPStatus, payload: dict[str, str]) -> None:
            encoded = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    port = int(os.getenv("DEMO_PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"OptiBot demo UI running at http://127.0.0.1:{port} (store: {store_name})")
    server.serve_forever()


if __name__ == "__main__":
    main()
