# Demo walkthrough

This script demonstrates authentication, RAG citations, attendance, the
human-approval workflow, and RBAC. Run the server in one Windows PowerShell
terminal:

```powershell
cd "E:\VS CODE\Projects\AI Engineering\day26-trevqor-ai-school"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --env-file .env
```

Use a second PowerShell terminal for the requests below.

## 1. Get teacher and admin tokens

The first server startup creates tables and seeds the users only if the users
table is empty:

| Role | Username | Password |
| --- | --- | --- |
| admin | `admin` | `admin123` |
| teacher | `teacher` | `teacher123` |

```powershell
$teacherToken = (curl.exe -s -H "Content-Type: application/json" `
  -d '{"username":"teacher","password":"teacher123"}' `
  http://127.0.0.1:8000/auth/token | ConvertFrom-Json).access_token

$adminToken = (curl.exe -s -H "Content-Type: application/json" `
  -d '{"username":"admin","password":"admin123"}' `
  http://127.0.0.1:8000/auth/token | ConvertFrom-Json).access_token
```

Both variables should contain a JWT. If authentication fails, confirm that the
server is running and that the database is a fresh or seeded database.

## 2. Ask a policy question as teacher

```powershell
curl.exe -s -H "Authorization: Bearer $teacherToken" `
  -H "Content-Type: application/json" `
  -d '{"question":"How are absences recorded?"}' `
  http://127.0.0.1:8000/ask |
  ConvertFrom-Json | ConvertTo-Json -Depth 10
```

Expected: HTTP 200, a grounded answer, `sources` containing
`attendance-policy.md`, and a retrieval score.

## 3. Get the attendance summary as teacher

```powershell
curl.exe -s -H "Authorization: Bearer $teacherToken" `
  http://127.0.0.1:8000/attendance/summary |
  ConvertFrom-Json | ConvertTo-Json -Depth 10
```

Expected: HTTP 200, a total student count, average attendance, threshold, and
below-threshold student list.

## 4. Start a report workflow as admin

```powershell
$workflow = curl.exe -s -X POST `
  -H "Authorization: Bearer $adminToken" `
  http://127.0.0.1:8000/workflows/report |
  ConvertFrom-Json

$workflow
```

Expected: HTTP 200 with a numeric `id` and `status: "pending_approval"`.

## 5. Approve the workflow

```powershell
curl.exe -s -X POST `
  -H "Authorization: Bearer $adminToken" `
  "http://127.0.0.1:8000/workflows/$($workflow.id)/approve" |
  ConvertFrom-Json | ConvertTo-Json -Depth 10
```

Expected: HTTP 200 with `status: "completed"` and a generated report.

## 6. Retrieve the completed workflow

```powershell
curl.exe -s -H "Authorization: Bearer $adminToken" `
  "http://127.0.0.1:8000/workflows/$($workflow.id)" |
  ConvertFrom-Json | ConvertTo-Json -Depth 10
```

Expected: HTTP 200, `status: "completed"`, and report details including
attendance summary and QA context.

## 7. Confirm teacher RBAC denial

```powershell
curl.exe -i -X POST `
  -H "Authorization: Bearer $teacherToken" `
  http://127.0.0.1:8000/workflows/report
```

Expected: HTTP 403. The JSON error includes `error.code: "forbidden"` and a
request ID.
