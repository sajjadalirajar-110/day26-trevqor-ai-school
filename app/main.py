import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth import verify_password
from app.config import Settings
from app.db import Database
from app.models import User
from app.repositories import (
    QARepository,
    UserRepository,
    WorkflowRepository,
)
from app.schemas import (
    AdminStatsResponse,
    AskRequest,
    AskResponse,
    AttendanceSummaryResponse,
    AuthTokenRequest,
    HistoryResponse,
    QAHistoryItem,
    ReportResponse,
    SourceChunk,
    TokenResponse,
    WorkflowCreateResponse,
    WorkflowListResponse,
    WorkflowResponse,
)
from app.services import AttendanceService, RAGProvider, ReportGenerator

LOGGER = logging.getLogger("app.request")
bearer_scheme = HTTPBearer(auto_error=False)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "missing")


def _error_content(
    request: Request, code: str, message: str
) -> dict[str, dict[str, str]]:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": _request_id(request),
        }
    }


def _error_code(status_code: int) -> str:
    return {
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        409: "conflict",
        422: "validation_error",
    }.get(status_code, "http_error")


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.database.init_db()
        yield

    app = FastAPI(
        title="Trevqor AI School Intelligence",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.state.settings = settings
    app.state.database = Database(settings.database_url)
    app.state.rag = RAGProvider(settings)
    app.state.attendance = AttendanceService()

    @app.middleware("http")
    async def observability(request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            LOGGER.error(
                json.dumps(
                    {
                        "event": "request_error",
                        "request_id": request_id,
                        "method": request.method,
                        "path": request.url.path,
                        "status": 500,
                        "duration_ms": duration_ms,
                    }
                )
            )
            return JSONResponse(
                status_code=500,
                headers={"X-Request-ID": request_id},
                content=_error_content(
                    request, "internal_error", "Internal server error"
                ),
            )

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        LOGGER.info(
            json.dumps(
                {
                    "event": "request_complete",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": duration_ms,
                }
            )
        )
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request, exc: HTTPException
    ) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return JSONResponse(
            status_code=exc.status_code,
            headers={"X-Request-ID": _request_id(request)},
            content=_error_content(
                request, _error_code(exc.status_code), message
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        del exc
        return JSONResponse(
            status_code=422,
            headers={"X-Request-ID": _request_id(request)},
            content=_error_content(
                request, "validation_error", "Invalid request"
            ),
        )

    def get_db(request: Request):
        session = request.app.state.database.session()
        try:
            yield session
        finally:
            session.close()

    def get_settings(request: Request) -> Settings:
        return request.app.state.settings

    def get_rag(request: Request) -> RAGProvider:
        return request.app.state.rag

    def get_attendance(request: Request) -> AttendanceService:
        return request.app.state.attendance

    def get_current_user(
        request: Request,
        db: Annotated[Session, Depends(get_db)],
        credentials: Annotated[
            HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
        ] = None,
    ):
        if credentials is not None:
            token = credentials.credentials
        else:
            authorization = request.headers.get("Authorization", "")
            scheme, _, token = authorization.partition(" ")
            if scheme.lower() != "bearer" or not token:
                raise HTTPException(
                    status_code=401,
                    detail="Missing or invalid bearer token",
                    headers={"WWW-Authenticate": "Bearer"},
                )
        try:
            payload = jwt.decode(
                token,
                request.app.state.settings.auth_secret_key,
                algorithms=["HS256"],
            )
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=401,
                detail="Missing or invalid bearer token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        user = UserRepository.get_by_username(db, str(payload.get("sub")))
        if user is None or payload.get("role") != user.role:
            raise HTTPException(
                status_code=401,
                detail="Missing or invalid bearer token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user

    def require_roles(*allowed_roles: str):
        def role_dependency(
            current_user: Annotated[User, Depends(get_current_user)],
        ):
            if current_user.role not in allowed_roles:
                raise HTTPException(status_code=403, detail="Role not permitted")
            return current_user

        return role_dependency

    admin_required = require_roles("admin")
    teacher_or_admin_required = require_roles("teacher", "admin")

    @app.get("/health")
    async def health(request: Request) -> dict[str, str]:
        return {
            "status": "ok",
            "environment": request.app.state.settings.app_env,
        }

    @app.post("/auth/token", response_model=TokenResponse)
    async def auth_token(
        credentials: AuthTokenRequest,
        db: Annotated[Session, Depends(get_db)],
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> TokenResponse:
        user = UserRepository.get_by_username(db, credentials.username)
        if user is None or not verify_password(
            credentials.password, user.password_hash
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        now = datetime.now(UTC)
        payload = {
            "sub": user.username,
            "role": user.role,
            "iat": now,
            "exp": now + timedelta(hours=1),
        }
        token = jwt.encode(payload, settings.auth_secret_key, algorithm="HS256")
        return TokenResponse(access_token=token)

    @app.post("/ask", response_model=AskResponse)
    async def ask(
        request: AskRequest,
        db: Annotated[Session, Depends(get_db)],
        settings: Annotated[Settings, Depends(get_settings)],
        rag: Annotated[RAGProvider, Depends(get_rag)],
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> AskResponse:
        question = request.question.strip()
        if not question:
            raise HTTPException(status_code=422, detail="Question cannot be empty")
        if len(question) > settings.max_question_chars:
            raise HTTPException(
                status_code=422,
                detail=f"Question exceeds {settings.max_question_chars} characters",
            )
        result = rag.ask(question)
        sources = [source for source in result.sources]
        QARepository.create(
            db,
            current_user.id,
            question,
            result.answer,
            sources,
            result.score,
        )
        return AskResponse(
            answer=result.answer,
            sources=[SourceChunk(**source) for source in sources],
            score=result.score,
        )

    @app.get("/attendance/summary", response_model=AttendanceSummaryResponse)
    async def attendance_summary(
        attendance: Annotated[AttendanceService, Depends(get_attendance)],
        current_user: Annotated[
            User, Depends(teacher_or_admin_required)
        ],
    ) -> AttendanceSummaryResponse:
        del current_user
        return AttendanceSummaryResponse(**attendance.summarize())

    @app.get("/history", response_model=HistoryResponse)
    async def history(
        db: Annotated[Session, Depends(get_db)],
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> HistoryResponse:
        records = QARepository.list_by_user(db, current_user.id)
        items = [
            QAHistoryItem(
                id=record.id,
                question=record.question,
                answer=record.answer,
                sources=[
                    SourceChunk(**source) for source in record.sources_json
                ],
                score=record.score,
                created_at=record.created_at,
            )
            for record in records
        ]
        return HistoryResponse(items=items)

    @app.post("/workflows/report", response_model=WorkflowCreateResponse)
    async def create_report_workflow(
        db: Annotated[Session, Depends(get_db)],
        current_user: Annotated[User, Depends(admin_required)],
    ) -> WorkflowCreateResponse:
        workflow = WorkflowRepository.create(
            db,
            current_user.id,
            current_user.username,
            current_user.role,
        )
        return WorkflowCreateResponse(id=workflow.id, status=workflow.status)

    def workflow_response(db: Session, workflow) -> WorkflowResponse:
        report = WorkflowRepository.get_report(db, workflow.id)
        report_response = None
        if report is not None:
            report_response = ReportResponse(
                report_text=report.report_text,
                attendance_summary=report.attendance_summary_json,
                qa_context=report.qa_context_json,
                created_at=report.created_at,
            )
        return WorkflowResponse(
            id=workflow.id,
            workflow_id=workflow.workflow_id,
            requester_username=workflow.requester_username,
            requester_role=workflow.requester_role,
            status=workflow.status,
            created_at=workflow.created_at,
            approved_at=workflow.approved_at,
            completed_at=workflow.completed_at,
            report_text=workflow.report_text,
            error=workflow.error,
            updated_at=workflow.updated_at,
            report=report_response,
        )

    @app.get("/workflows", response_model=WorkflowListResponse)
    async def list_workflows(
        db: Annotated[Session, Depends(get_db)],
        current_user: Annotated[User, Depends(admin_required)],
        limit: Annotated[int, Query(ge=1, le=100)] = 100,
    ) -> WorkflowListResponse:
        del current_user
        workflows = WorkflowRepository.list_latest(db, limit)
        return WorkflowListResponse(
            items=[workflow_response(db, workflow) for workflow in workflows]
        )

    @app.get("/workflows/{workflow_id}", response_model=WorkflowResponse)
    async def get_workflow(
        workflow_id: int,
        db: Annotated[Session, Depends(get_db)],
        current_user: Annotated[User, Depends(admin_required)],
    ) -> WorkflowResponse:
        del current_user
        workflow = WorkflowRepository.get_by_id(db, workflow_id)
        if workflow is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        return workflow_response(db, workflow)

    @app.post(
        "/workflows/{workflow_id}/approve",
        response_model=WorkflowResponse,
    )
    async def approve_workflow(
        workflow_id: int,
        db: Annotated[Session, Depends(get_db)],
        attendance: Annotated[AttendanceService, Depends(get_attendance)],
        current_user: Annotated[User, Depends(admin_required)],
    ) -> WorkflowResponse:
        workflow = WorkflowRepository.get_by_id(db, workflow_id)
        if workflow is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        if workflow.status != "pending_approval":
            raise HTTPException(
                status_code=409,
                detail="Workflow is not pending approval",
            )
        WorkflowRepository.begin_approval(db, workflow)
        try:
            attendance_summary = attendance.summarize()
            qa_records = QARepository.list_latest(db, current_user.id)
            generated = ReportGenerator.generate(attendance_summary, qa_records)
            WorkflowRepository.complete(
                db,
                workflow,
                generated["report_text"],
                generated["attendance_summary"],
                generated["qa_context"],
            )
        except Exception as exc:
            WorkflowRepository.fail(db, workflow, str(exc))
            raise
        return workflow_response(db, workflow)

    @app.post(
        "/workflows/{workflow_id}/reject",
        response_model=WorkflowResponse,
    )
    async def reject_workflow(
        workflow_id: int,
        db: Annotated[Session, Depends(get_db)],
        current_user: Annotated[User, Depends(admin_required)],
    ) -> WorkflowResponse:
        del current_user
        workflow = WorkflowRepository.get_by_id(db, workflow_id)
        if workflow is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        if workflow.status != "pending_approval":
            raise HTTPException(
                status_code=409,
                detail="Workflow is not pending approval",
            )
        WorkflowRepository.reject(db, workflow)
        return workflow_response(db, workflow)

    @app.get("/admin/stats", response_model=AdminStatsResponse)
    async def admin_stats(
        db: Annotated[Session, Depends(get_db)],
        current_user: Annotated[User, Depends(admin_required)],
    ) -> AdminStatsResponse:
        del current_user
        return AdminStatsResponse(
            users=UserRepository.count(db),
            qa_records=QARepository.count(db),
            workflows=WorkflowRepository.count(db),
        )

    return app


app = create_app()
