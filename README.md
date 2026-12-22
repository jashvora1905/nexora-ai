# Nexora — Phase 1

Phase 1 turns the original single-user Flask/Ollama prototype into a multi-user application foundation. It adds account registration/login, signed HTTP-only JWT cookies with CSRF protection, persistent users/conversations/messages, ownership checks, API validation, database migrations, tests, and a Docker Compose PostgreSQL setup.

**Phase 1 scope:** AI generation is intentionally not connected to the message-send flow yet. Messages can be persisted; Phase 2 will connect the chat service and add streaming/model routing. This avoids pretending that the current persistence milestone already includes the AI engine.

## Requirements
- Python 3.10+
- For local quick start: SQLite (included with Python)
- For PostgreSQL: Docker Desktop
- Optional for Phase 2: Ollama and a local model

## Local setup (Windows PowerShell)
```powershell
cd nexora_phase1
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
Edit `.env`: for SQLite, set `DATABASE_URL=sqlite:///nexora.db`. Replace both secret values with long random values. Then:
```powershell
flask --app run.py db init
flask --app run.py db migrate -m "create users conversations messages"
flask --app run.py db upgrade
python run.py
```
Open http://127.0.0.1:5000.

If the `migrations` folder already contains migration scripts, skip `db init` and run only `db upgrade`.

## PostgreSQL with Docker
1. Copy `.env.example` to `.env` and keep the sample `DATABASE_URL` for the local Compose database.
2. Change `SECRET_KEY` and `JWT_SECRET_KEY` before use.
3. Run `docker compose up --build`.
4. In a second terminal, run migrations inside the web container:
```powershell
docker compose exec web flask --app run.py db init
docker compose exec web flask --app run.py db migrate -m "initial schema"
docker compose exec web flask --app run.py db upgrade
```
For a real deployment, generate and commit migration scripts during development rather than running `db init` in a deployed container.

## Tests
```powershell
pytest -q
```

## API overview
All endpoints are same-origin under `/api`. Authentication is cookie-based; the JWT extension sets an HTTP-only access cookie and a readable CSRF cookie. For authenticated POST/PATCH/DELETE requests, send the value of the `csrf_access_token` cookie in the `X-CSRF-TOKEN` header. The bundled frontend uses same-origin requests; for API clients, follow this CSRF requirement.

- `POST /api/auth/register` — `{name,email,password}`
- `POST /api/auth/login` — `{email,password}`
- `POST /api/auth/logout`
- `GET /api/auth/me`
- `GET /api/conversations`
- `POST /api/conversations` — optional `{title}`
- `GET /api/conversations/<id>`
- `PATCH /api/conversations/<id>` — `{title}`
- `DELETE /api/conversations/<id>`
- `POST /api/conversations/<id>/messages` — `{role,content}`
- `GET /health`

## Important production checklist
- Set unique high-entropy `SECRET_KEY` and `JWT_SECRET_KEY` values.
- Set `COOKIE_SECURE=true` behind HTTPS.
- Use managed PostgreSQL, backups, TLS and restricted database credentials.
- Configure rate limiting, account verification, password reset, audit logging and operational monitoring before public launch.
- Add a restrictive reverse-proxy/security-header policy and review dependency updates.
- Do not expose Flask's development server to the public internet.

## Project layout
`app/routes` contains API endpoints; `app/models` contains SQLAlchemy models; `app/services` is reserved for Phase 2+ business/LLM services; `app/config.py` centralizes configuration; `tests` contains automated tests.
