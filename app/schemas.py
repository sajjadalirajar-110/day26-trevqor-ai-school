from datetime import datetime

from pydantic import BaseModel, Field


class AuthTokenRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=255)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AskRequest(BaseModel):
    question: str = Field(min_length=1)


class SourceChunk(BaseModel):
    source: str
    score: float
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    score: float


class AttendanceStudent(BaseModel):
    name: str
    attendance_percent: float


class AttendanceSummaryResponse(BaseModel):
    total_students: int
    average_attendance_percent: float
    threshold_percent: float
    below_threshold_count: int
    below_threshold_students: list[AttendanceStudent]
    summary: str


class WorkflowCreateResponse(BaseModel):
    id: int
    status: str


class ReportResponse(BaseModel):
    report_text: str
    attendance_summary: dict
    qa_context: list[dict]
    created_at: datetime


class WorkflowResponse(BaseModel):
    id: int
    workflow_id: int
    requester_username: str
    requester_role: str
    status: str
    created_at: datetime
    approved_at: datetime | None
    completed_at: datetime | None
    report_text: str | None
    error: str | None
    updated_at: datetime
    report: ReportResponse | None = None


class WorkflowListResponse(BaseModel):
    items: list[WorkflowResponse]


class QAHistoryItem(BaseModel):
    id: int
    question: str
    answer: str
    sources: list[SourceChunk]
    score: float
    created_at: datetime


class HistoryResponse(BaseModel):
    items: list[QAHistoryItem]


class AdminStatsResponse(BaseModel):
    users: int
    qa_records: int
    workflows: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
