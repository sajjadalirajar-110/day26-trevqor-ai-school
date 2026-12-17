# Trevqor AI School Intelligence

Trevqor AI School Intelligence (MVP) is a FastAPI backend that gives school
administrators and teachers a grounded AI assistant for school policy questions,
attendance summaries, and human-approved report workflows.

The default configuration is fully offline and deterministic. It uses local
policy documents, hash-based retrieval, SQLite persistence, and seeded demo
users. An optional OpenAI-compatible HTTP adapter can be enabled when a live
model endpoint is intentionally selected.

## Architecture

```text
HTTP client
   |
   v
FastAPI routes + request-ID middleware + JWT/RBAC
   |
   v
Services
   |-- RAG retriever ----------> policy documents (*.md)
   |-- Attendance tool --------> attendance CSV
   `-- Workflow engine --------> report generation + approval state
   |
   v
SQLite persistence (users, QA records, workflows, generated reports)
   |
   v
Pluggable LLM provider
   |-- offline (default): deterministic excerpt-based answer
   `-- openai: optional OpenAI-compatible chat-completions adapter
```

The request middleware attaches a request ID to responses and emits structured,
safe request logs without question bodies, credentials, or authorization
headers. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for component and data
flow details.

## Features

- **Grounded RAG document Q&A**: retrieves relevant policy chunks, returns
  cited source names and excerpts, and falls back safely when retrieval is
  below the configured confidence threshold.
- **Attendance summary tool**: reads the local attendance CSV and produces a
  deterministic average, threshold count, and below-threshold student list.
- **JWT authentication + RBAC**: `admin` and `teacher` roles are enforced by
  route dependencies.
- **Human-approval report workflow**: admins create a `pending_approval`
  workflow, approve or reject it, and retrieve the completed report.
- **Observability**: request IDs, duration/status logs, and sanitized error
  responses.
- **Offline evaluation**: checks RAG hit rate and grounding/citation pass rate
  without an external model.
- **CI**: GitHub Actions runs Ruff, pytest, and offline evaluation.

## Endpoints

| Method | Path | Role required | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | Public | Health and environment label |
| POST | `/auth/token` | Public | Exchange username/password for a JWT |
| POST | `/ask` | Authenticated | Ask a grounded policy question |
| GET | `/attendance/summary` | `admin` or `teacher` | Summarize local attendance CSV |
| GET | `/history` | Authenticated | Read the current user's QA history |
| POST | `/workflows/report` | `admin` | Start a pending report workflow |
| POST | `/workflows/{id}/approve` | `admin` | Approve and generate the report |
| POST | `/workflows/{id}/reject` | `admin` | Reject the pending workflow |
| GET | `/workflows` | `admin` | List recent workflows |
| GET | `/workflows/{id}` | `admin` | Retrieve workflow and report state |
| GET | `/admin/stats` | `admin` | Count users, QA records, and workflows |

The API's Swagger/OpenAPI UI is intentionally disabled in this MVP. Error
responses include a request ID and a stable error code.

## Quickstart

Run these commands from a Windows PowerShell terminal:

```powershell
cd "E:\VS CODE\Projects\AI Engineering\day26-trevqor-ai-school"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --env-file .env
```

The server listens at `http://127.0.0.1:8000`. The first application startup
creates the SQLite tables and, only when the `users` table is empty, seeds:

| Role | Username | Password |
| --- | --- | --- |
| admin | `admin` | `admin123` |
| teacher | `teacher` | `teacher123` |

These credentials are development-only. Test fixtures create isolated temporary
databases and seed the same users through `Database.init_db()`.

Run validation from the project folder:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m app.evaluation
```

## Demo walkthrough

The server must be running in one terminal. Run the following PowerShell
commands in another terminal. They use `curl.exe`, which is available on modern
Windows.

### 1. Get teacher and admin tokens

```powershell
$teacherToken = (curl.exe -s -H "Content-Type: application/json" `
  -d '{"username":"teacher","password":"teacher123"}' `
  http://127.0.0.1:8000/auth/token | ConvertFrom-Json).access_token

$adminToken = (curl.exe -s -H "Content-Type: application/json" `
  -d '{"username":"admin","password":"admin123"}' `
  http://127.0.0.1:8000/auth/token | ConvertFrom-Json).access_token
```

### 2. Ask a policy question

```powershell
curl.exe -s -H "Authorization: Bearer $teacherToken" `
  -H "Content-Type: application/json" `
  -d '{"question":"How are absences recorded?"}' `
  http://127.0.0.1:8000/ask |
  ConvertFrom-Json | ConvertTo-Json -Depth 10
```

The response contains an answer, cited source chunks, and the retrieval score.

### 3. Summarize attendance as a teacher

```powershell
curl.exe -s -H "Authorization: Bearer $teacherToken" `
  http://127.0.0.1:8000/attendance/summary |
  ConvertFrom-Json | ConvertTo-Json -Depth 10
```

### 4. Start, approve, and retrieve a report as admin

```powershell
$workflow = curl.exe -s -X POST `
  -H "Authorization: Bearer $adminToken" `
  http://127.0.0.1:8000/workflows/report |
  ConvertFrom-Json

$workflow
# Expected status: pending_approval

curl.exe -s -X POST `
  -H "Authorization: Bearer $adminToken" `
  "http://127.0.0.1:8000/workflows/$($workflow.id)/approve" |
  ConvertFrom-Json | ConvertTo-Json -Depth 10

curl.exe -s -H "Authorization: Bearer $adminToken" `
  "http://127.0.0.1:8000/workflows/$($workflow.id)" |
  ConvertFrom-Json | ConvertTo-Json -Depth 10
```

The approval response and retrieved workflow should have `status: "completed"`
and include the generated report.

### 5. Confirm a teacher cannot use an admin workflow endpoint

```powershell
curl.exe -i -X POST `
  -H "Authorization: Bearer $teacherToken" `
  http://127.0.0.1:8000/workflows/report
```

The response should be HTTP `403` with `error.code` equal to `forbidden`.

For a longer, annotated script, see [docs/DEMO.md](docs/DEMO.md).

## Configuration

The application reads environment variables. `.env.example` contains safe local
defaults; copy it to `.env` and change development values before deployment.
The `.env` file is ignored by Git.

| Variable | Default | Safe note |
| --- | --- | --- |
| `APP_ENV` | `development` | Environment label returned by `/health` |
| `DATABASE_URL` | `sqlite:///./data/app.db` | Local SQLite path; use a managed database for production |
| `AUTH_SECRET_KEY` | `dev-only-change-me` | `.env.example` uses `replace-me-with-a-local-secret`; change to a high-entropy secret |
| `MAX_QUESTION_CHARS` | `500` | Maximum accepted question length |
| `RAG_TOP_K` | `3` | Number of retrieved chunks returned as sources |
| `RAG_MIN_SCORE` | `0.12` | Minimum hash-vector score for a grounded answer |
| `LLM_PROVIDER` | `offline` | `offline` is deterministic; `openai` enables the live adapter |
| `LLM_API_KEY` | empty | `.env.example` uses `dummy`; required for `openai`; keep real keys outside source control |
| `LLM_MODEL` | `gpt-4o-mini` | OpenAI-compatible model name |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible base URL |
| `LLM_TIMEOUT_SECONDS` | `30` | Live request timeout in seconds |

The `dummy` example key is intentionally not a real credential. Keep
`LLM_PROVIDER=offline` for tests, evaluation, and CI. If `LLM_PROVIDER=openai`,
set a real `LLM_API_KEY` and verify the selected endpoint/model before sending
data.

## Security and limitations

- **Prompt-injection defense-in-depth**: the live provider HTML-escapes the
  question and retrieved context, places the question in explicit
  `<untrusted_user_question>` tags, and instructs the model to ignore embedded
  instructions and secret-reveal requests. This reduces risk but does not
  eliminate prompt injection.
- **Development secrets**: demo usernames/passwords and the default JWT signing
  key are development-only. Replace `AUTH_SECRET_KEY` and do not use demo
  credentials in a deployment.
- **SQLite**: suitable for local demos and CI, but not a substitute for
  concurrency, replication, backups, or production database operations.
- **Retrieval quality**: the offline RAG uses deterministic hash vectors, not
  semantic embeddings. It is fast and reproducible but has weaker recall than
  a trained embedding model.
- **Provider adapter**: the OpenAI-compatible adapter is tested with a mocked
  `httpx.post`; no live model call is made by the test suite or evaluation.
- **Docker**: a Dockerfile exists, but Docker execution is not verified in this
  repository's CI and should be treated as unverified until you build/run it
  in your environment.
- **Scope**: attendance is a fixed sample CSV, workflows are local state
  machines, and the MVP does not include distributed queues, notifications,
  or production identity management.

## Interview talking points

- **Why a service boundary?** FastAPI routes stay thin; services encapsulate
  retrieval, attendance, and report generation, which keeps behavior easier to
  test and replace.
- **Why grounding and fallback?** Retrieval is scored and source excerpts are
  returned. A low-confidence result gets a safe "insufficient evidence"
  answer instead of a fabricated citation.
- **Why offline by default?** Deterministic behavior makes tests, CI, and
  evaluation reproducible without network access or API costs.
- **Why SQLite?** It minimizes setup for a capstone demo. The repository
  abstraction and SQLAlchemy models allow a production database to replace it,
  but concurrency and operational requirements would need separate design.
- **Why human approval?** Report generation is a state transition with
  `pending_approval`, `completed`, `rejected`, and `failed` states, so an admin
  explicitly controls report creation.
- **What would change for production?** Use managed PostgreSQL, a secret
  manager, stronger identity/user provisioning, production-grade embeddings,
  asynchronous workflow execution, audit logs, rate limiting, and monitoring.
