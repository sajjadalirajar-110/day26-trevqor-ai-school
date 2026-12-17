from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import GeneratedReport, QARecord, User, Workflow, utc_now


class UserRepository:
    @staticmethod
    def get_by_username(session: Session, username: str) -> User | None:
        return session.query(User).filter(User.username == username).one_or_none()

    @staticmethod
    def get_by_id(session: Session, user_id: int) -> User | None:
        return session.get(User, user_id)

    @staticmethod
    def count(session: Session) -> int:
        return session.query(func.count(User.id)).scalar()


class QARepository:
    @staticmethod
    def create(
        session: Session,
        user_id: int,
        question: str,
        answer: str,
        sources: list[dict],
        score: float,
    ) -> QARecord:
        record = QARecord(
            user_id=user_id,
            question=question,
            answer=answer,
            sources_json=sources,
            score=score,
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        return record

    @staticmethod
    def list_by_user(
        session: Session, user_id: int, limit: int = 100
    ) -> list[QARecord]:
        return (
            session.query(QARecord)
            .filter(QARecord.user_id == user_id)
            .order_by(QARecord.created_at.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def list_latest(session: Session, user_id: int, limit: int = 5) -> list[QARecord]:
        return (
            session.query(QARecord)
            .filter(QARecord.user_id == user_id)
            .order_by(QARecord.created_at.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def count(session: Session) -> int:
        return session.query(func.count(QARecord.id)).scalar()


class WorkflowRepository:
    @staticmethod
    def create(
        session: Session,
        user_id: int,
        requester_username: str | None = None,
        requester_role: str | None = None,
    ) -> Workflow:
        user = session.get(User, user_id)
        if user is None:
            raise ValueError(f"User not found: {user_id}")
        workflow = Workflow(
            user_id=user_id,
            requester_username=requester_username or user.username,
            requester_role=requester_role or user.role,
            status="pending_approval",
            context_json={"type": "attendance_report"},
        )
        session.add(workflow)
        session.commit()
        session.refresh(workflow)
        return workflow

    @staticmethod
    def get_by_id(session: Session, workflow_id: int) -> Workflow | None:
        return session.get(Workflow, workflow_id)

    @staticmethod
    def list_latest(session: Session, limit: int = 100) -> list[Workflow]:
        return (
            session.query(Workflow)
            .order_by(Workflow.created_at.desc(), Workflow.id.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def begin_approval(session: Session, workflow: Workflow) -> Workflow:
        workflow.status = "approved"
        workflow.approved_at = utc_now()
        workflow.error = None
        session.commit()
        session.refresh(workflow)
        return workflow

    @staticmethod
    def complete(
        session: Session,
        workflow: Workflow,
        report_text: str,
        attendance_summary: dict,
        qa_context: list[dict],
    ) -> GeneratedReport:
        report = GeneratedReport(
            workflow_id=workflow.id,
            report_text=report_text,
            attendance_summary_json=attendance_summary,
            qa_context_json=qa_context,
        )
        workflow.status = "completed"
        workflow.report_text = report_text
        workflow.completed_at = utc_now()
        workflow.error = None
        workflow.report_result_json = {
            "report_text": report_text,
            "attendance_summary": attendance_summary,
            "qa_context": qa_context,
        }
        session.add(report)
        session.commit()
        session.refresh(report)
        session.refresh(workflow)
        return report

    @staticmethod
    def reject(session: Session, workflow: Workflow) -> Workflow:
        workflow.status = "rejected"
        workflow.report_text = None
        workflow.error = None
        session.commit()
        session.refresh(workflow)
        return workflow

    @staticmethod
    def fail(session: Session, workflow: Workflow, error: str) -> Workflow:
        workflow.status = "failed"
        workflow.report_text = None
        workflow.error = error
        session.commit()
        session.refresh(workflow)
        return workflow

    @staticmethod
    def get_report(session: Session, workflow_id: int) -> GeneratedReport | None:
        return (
            session.query(GeneratedReport)
            .filter(GeneratedReport.workflow_id == workflow_id)
            .one_or_none()
        )

    @staticmethod
    def count(session: Session) -> int:
        return session.query(func.count(Workflow.id)).scalar()
