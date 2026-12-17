# Architecture

## System overview

```text
HTTP client
   |
   v
FastAPI routes
   |-- request-ID middleware
   |-- JWT authentication
   `-- role-based dependencies
   |
   v
Application services
   |-- RAG retriever --> markdown policy documents
   |-- Attendance tool -> attendance CSV
   `-- Workflow engine -> report generation and approval state
   |
   v
SQLite persistence
   |-- users
   |-- qa_records
   |-- workflows
   `-- generated_reports
   |
   v
Pluggable LLM provider
   |-- offline (default)
   `-- openai-compatible adapter (optional)
```

## Request flow

1. The request-ID middleware assigns a UUID and records method, path, status,
   duration, and request ID. It does not log request bodies or authorization
   headers.
2. Public routes are `/health` and `/auth/token`. Protected routes require a JWT.
3. `get_current_user` verifies the signed token and reloads the user from SQLite,
   including the role.
4. Role dependencies allow either `admin`/`teacher` or admin-only access.
5. `/ask` validates and trims the question, retrieves chunks, asks the selected
   provider, writes the QA record, and returns answer/source metadata.
6. `/attendance/summary` reads the local CSV and returns a deterministic
   summary.
7. Report workflows are created by admins in `pending_approval`. Approval
   snapshots attendance and recent QA context, generates a report, and moves
   the workflow to `completed`. Rejection moves it to `rejected`.

## RAG and provider boundary

`RAGProvider` loads markdown policy documents, splits each document by heading,
and creates a deterministic 256-dimensional hash vector for each chunk.
Cosine similarity ranks chunks. If the top score is below `RAG_MIN_SCORE`, the
provider is not called and a safe insufficient-evidence answer is returned.

The provider interface is `LLMProvider.answer(question, context_chunks)`.
`OfflineProvider` returns a deterministic excerpt-based answer. The optional
`OpenAIProvider` sends a chat-completions request to `LLM_BASE_URL`, with the
question escaped and delimited as untrusted data.

The offline hash vectors are reproducible and dependency-free, but they are not
semantic embeddings. The optional adapter is intentionally pluggable; live
provider behavior is not exercised by CI or offline evaluation.

## Persistence

SQLAlchemy defines:

- `users`: login identity, PBKDF2-HMAC-SHA256 password hash, and role.
- `qa_records`: question, answer, source JSON, score, and owning user.
- `workflows`: requester, status, timestamps, and report/error state.
- `generated_reports`: report text plus attendance and QA context snapshots.

`Database.init_db()` creates tables and seeds `admin`/`teacher` only when the
users table is empty. Tests use isolated temporary SQLite databases.

## Operational boundaries

- SQLite is appropriate for a local MVP and CI. Production scale requires a
  managed database, migrations, backups, and concurrency/availability design.
- The current report workflow is synchronous and local. A production system
  could move it to a queue and add durable audit events.
- Authentication is JWT-based with an application signing key. Production
  deployments need secret management, identity provisioning, rotation, and
  appropriate token/session policies.
