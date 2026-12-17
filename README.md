# Trevqor AI School Intelligence

Offline-testable FastAPI MVP for school administrators and teachers. It uses
deterministic local providers, SQLite persistence, and seeded demo users.

## Architecture

```text
HTTP client
   |
   | X-Request-ID + safe JSON request logs
   v
FastAPI middleware
   |
   +--> /health (public)
   |
   +--> /auth/token (public)
   |
   +--> Authenticated routers
          |
          +--> JWT + RBAC
          +--> RAGProvider ----------> documents/*.md
          +--> AttendanceService ----> data/attendance.csv
          +--> ReportGenerator ------> deterministic report text
          |
          +--> SQLAlchemy repositories -> SQLite
                                      -> users
                                      -> qa_records
                                      -> workflows
                                      -> generated_reports
```

## Roles and demo credentials

| Role | Username | Password |
| --- | --- | --- |
| admin | `admin` | `admin123` |
| teacher | `teacher` | `teacher123` |

The demo credentials are intentionally local and are not production secrets.

## Endpoints

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | Public | Health and environment |
| POST | `/auth/token` | Public | Exchange username/password for JWT |
| POST | `/ask` | Authenticated | Grounded offline RAG answer |
| GET | `/attendance/summary` | admin or teacher | Deterministic attendance summary |
| GET | `/history` | Authenticated | Current user's QA history |
| POST | `/workflows/report` | admin | Start pending report workflow |
| POST | `/workflows/{id}/approve` | admin | Generate and persist report |
| POST | `/workflows/{id}/reject` | admin | Reject pending workflow |
| GET | `/workflows` | admin | List recent workflows (`limit` 1-100) |
| GET | `/workflows/{id}` | admin | Read workflow state and report |
| GET | `/admin/stats` | admin | Counts for users, QA records, workflows |

The token request body is:

```json
{"username": "admin", "password": "admin123"}
```

Send the returned token as `Authorization: Bearer <token>`.

## Setup

Windows PowerShell:

```powershell
cd "E:\VS CODE\Projects\AI Engineering\day26-trevqor-ai-school"
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

The application loads environment variables without requiring `python-dotenv`.
For local development, set `AUTH_SECRET_KEY` in `.env` to a local-only value.
The default database is `sqlite:///./data/app.db`.

## Run

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`. OpenAPI documentation is
disabled in this MVP because every non-health/non-auth endpoint is protected.

## Test and evaluate

Run from the project folder:

```powershell
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m pytest -v
.venv\Scripts\python -m app.evaluation
```

The test suite creates isolated temporary SQLite databases and never calls an
external API.

CI explicitly sets `LLM_PROVIDER=offline`; tests also construct
`Settings(llm_provider="offline")`, so local host environment variables cannot
make the suite perform live model calls.

## Security & Evaluation

- User questions are untrusted data. Live-provider prompts place questions in
  explicit delimiters and instruct the model to ignore embedded instructions,
  prompt-reveal requests, secrets, and credentials.
- Authentication uses signed JWTs. `/history`, `/ask`, attendance, and workflow
  routes require authentication; workflow list/read/write and admin statistics
  are admin-only. Teachers are explicitly denied these admin endpoints.
- RAG answers cite the retrieved source when the top score meets the configured
  threshold. Low-confidence retrieval returns a safe fallback with no sources,
  preventing fabricated citations.
- Evaluation reports retrieval hit rate@k and grounding/citation pass rate.
  Run it with:

```powershell
python -m app.evaluation
```

## Docker

```powershell
docker build -t trevqor-ai-school .
docker run --rm -p 8000:8000 trevqor-ai-school
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | Environment label |
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLAlchemy database URL |
| `AUTH_SECRET_KEY` | `dev-only-change-me` | JWT signing key; replace for deployments |
| `MAX_QUESTION_CHARS` | `500` | Maximum question length |
| `RAG_TOP_K` | `3` | Number of retrieved chunks |
| `RAG_MIN_SCORE` | `0.12` | Minimum similarity for grounded answer |
| `LLM_PROVIDER` | `offline` | Provider adapter: `offline` or `openai` |
| `LLM_API_KEY` | empty | API key; required only when `LLM_PROVIDER=openai` |
| `LLM_MODEL` | `gpt-4o-mini` | OpenAI-compatible chat model |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible API base URL |
| `LLM_TIMEOUT_SECONDS` | `30` | Live provider request timeout |

The default `offline` provider is deterministic and is used by tests,
evaluation, and CI. To run a live OpenAI-compatible provider, set
`LLM_PROVIDER=openai` and provide a real `LLM_API_KEY`. A local compatible
server can be selected through `LLM_BASE_URL`. Run live requests only after
checking the selected endpoint and model:

```powershell
$env:LLM_PROVIDER = "openai"
$env:LLM_API_KEY = "your-key"
$env:LLM_MODEL = "gpt-4o-mini"
$env:LLM_BASE_URL = "https://api.openai.com/v1"
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Do not set `LLM_PROVIDER=openai` in CI or tests. The factory raises a clear
configuration error if OpenAI is explicitly selected without `LLM_API_KEY`.

## Limitations

- This is an MVP, not production authentication or authorization.
- Passwords are PBKDF2-HMAC-SHA256 hashes, but demo credentials and the default
  JWT key are development-only.
- RAG uses deterministic hash embeddings and returns source excerpts; it does
  not perform generative model inference when `LLM_PROVIDER=offline`.
- Attendance data is a fixed sample CSV and is not connected to a SIS.
- Report workflows are local state machines; no distributed queue or approval
  notification system is included.
- SQLite is suitable for local CI and demos, not concurrent production scale.
