# Nexora — Phase 3: Memory & Personalization

Nexora is a ChatGPT-like conversational AI application. Phase 2 adds a real, streaming LLM chat experience on top of the Phase 1 Flask, authentication, and persistent conversation foundation.

## Phase 3 capabilities

- User-controlled long-term memory with enable/disable setting.
- Conservative automatic memory capture for explicit first-person facts, preferences, work, learning topics, and goals after successful responses.
- Manual memory creation and deletion, with source/category labels.
- Memory and preferences injected into the system context for future conversations.
- Per-user response style, preferred language, and custom instructions.
- Memory data is isolated by authenticated user and can be reviewed or deleted.

## Phase 2 capabilities

- Local LLM inference through [Ollama](https://ollama.com/).
- Configurable Ollama endpoint, default model, timeout, and context-history limit.
- Model discovery from the local Ollama instance and an in-app model selector.
- Server-Sent Events (SSE) streaming so generated text appears incrementally.
- Per-conversation context loaded from persistent messages; no process-global chat history.
- Persistent user and assistant messages, including model and token usage metadata when Ollama supplies it.
- Stop generation by cancelling the browser request.
- Regenerate the latest assistant response.
- Conversation create, open, rename, delete, and persistence across reloads.
- Safe basic Markdown rendering, code blocks, copy response, and responsive chat interface.
- User-specific conversation authorization and structured model connection errors.

## Requirements

- Python 3.10+
- Ollama installed and running locally
- At least one Ollama chat model pulled locally
- SQLite for local development, or PostgreSQL for a shared deployment

## Windows setup

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set strong, unique values for `SECRET_KEY` and `JWT_SECRET_KEY`. The default local model is `qwen3:1.7b`. Make sure it is installed:

```powershell
ollama pull qwen3:1.7b
ollama serve
```

If Ollama is already running as a background service, the `ollama serve` command may report that the port is in use; in that case, leave the existing service running.

Start the application:

```powershell
python run.py
```

Open http://127.0.0.1:5000, create an account, and start a chat. The model selector displays models available from the configured Ollama server. If the model selector shows only the configured default while Ollama is offline, start Ollama and refresh the page.

## Database migrations

For an existing Phase 2 installation, back up your database and apply the included Phase 3 migration:

```powershell
flask --app run.py db upgrade
```

The migration adds personalization columns to `users` and creates the `memories` table. New installations should run the normal migration setup below.

The Phase 2 `messages` table adds nullable metadata columns: `model_name`, `prompt_tokens`, and `completion_tokens`.

**New installation:**

```powershell
flask --app run.py db init
flask --app run.py db migrate -m "Initial Nexora schema"
flask --app run.py db upgrade
```

**Existing Phase 1 installation with an initialized migrations directory:**

```powershell
flask --app run.py db migrate -m "Add LLM message metadata"
flask --app run.py db upgrade
```

Review generated migration scripts before applying them to any important database. Back up the database first.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | Local SQLite file | SQLAlchemy database URL |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `qwen3:1.7b` | Default model name |
| `OLLAMA_TIMEOUT` | `180` | Read timeout in seconds |
| `CHAT_HISTORY_LIMIT` | `24` | Maximum prior messages sent as conversation context |
| `LLM_SYSTEM_PROMPT` | Nexora assistant instructions | Base behavior instructions sent before conversation history |
| `MEMORY_MAX_ITEMS` | `50` | Maximum saved memories included in each prompt |
| `COOKIE_SECURE` | `false` | Set `true` behind HTTPS in production |
| `SECRET_KEY` | Must be configured | Flask secret |
| `JWT_SECRET_KEY` | Must be configured | JWT signing secret |

## API overview

All API endpoints except `/health` and the page route require an authenticated JWT cookie where indicated.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/chat/models` | Discover models and connection status |
| `POST` | `/api/chat/<conversation_id>/stream` | Save user prompt and stream an assistant response as SSE |
| `POST` | `/api/chat/<conversation_id>/regenerate` | Replace the latest assistant response with a newly generated one |
| `GET` | `/api/conversations` | List current user's conversations |
| `GET` | `/api/conversations/<id>` | Read conversation and messages |
| `POST` | `/api/conversations` | Create conversation |
| `PATCH` | `/api/conversations/<id>` | Rename conversation |
| `DELETE` | `/api/conversations/<id>` | Delete conversation |
| `GET/PUT` | `/api/personalization` | Read/update memory and response preferences |
| `GET/POST` | `/api/personalization/memories` | List/add saved memories |
| `DELETE` | `/api/personalization/memories/<id>` | Delete a saved memory |

The SSE stream emits `start`, `token`, `done`, or `error` events. Assistant messages are committed only after generation completes successfully. The user prompt is committed before inference, so it remains in the conversation if generation is interrupted.

## Tests

```powershell
pytest -q
```

The Phase 2 route tests mock the Ollama stream; they do not require a running model. For an end-to-end smoke test, start Ollama and use the web interface.

## Docker

The existing Docker Compose setup starts the Flask application and PostgreSQL. For Ollama, either run Ollama on the host and configure a reachable `OLLAMA_BASE_URL`, or add an Ollama service with a suitable model volume and hardware configuration. The default `127.0.0.1` inside a container points to the container itself, not the host machine.

## Important production notes

This is a development/portfolio milestone, not a fully hardened public service. Before public deployment, add rate limiting and quotas, request-size and inference concurrency controls, HTTPS, secure secret provisioning, operational monitoring, and a deployment-specific Ollama/network configuration. Do not commit `.env`, API keys, database passwords, or user data.

## Development phases

- Phase 1 — Modular Flask foundation, authentication, database, and persistent conversations.
- **Phase 2 — Streaming LLM chat engine, Ollama integration, model selection, and conversation context.**
- **Phase 3 — Memory and personalization.**
- Phase 4 — Document intelligence and RAG.
- Phase 5 — Data analysis and web research.
- Phase 6 — Production hardening, deployment, and monitoring.

## Phase 4: Document Intelligence & RAG

Nexora includes a private document knowledge base. Open **Knowledge base** in the header to upload, review, or delete files. Supported formats are PDF, DOCX, PPTX, XLSX, CSV, TXT, and Markdown (12 MB per file by default). Documents are extracted locally, split into overlapping text sections, and stored per account. When you ask a question, Nexora retrieves relevant sections from your own documents and adds them to the Ollama prompt. Answers include source filename and page/slide references when available.

### Phase 4 setup

1. Install the updated Python packages:
   ```powershell
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Apply the database migration:
   ```powershell
   flask --app run.py db upgrade
   ```
3. (Recommended for semantic search) Pull the local embedding model:
   ```powershell
   ollama pull nomic-embed-text
   ```
4. Start Nexora:
   ```powershell
   python run.py
   ```

If the embedding model is not installed or unavailable, Nexora automatically falls back to keyword-based retrieval. For semantic retrieval, set `OLLAMA_EMBED_MODEL` in `.env` to an installed Ollama embedding model. Uploaded files are stored under `uploads/<user_id>/`; keep this directory backed up and private. The `uploads/` folder is excluded from source control.

Scanned/image-only PDFs do not contain extractable text and currently require OCR before upload. Document extraction and indexing happen synchronously during upload, so very large or complex files may take a little time.
