from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Role(StrEnum):
    ADMIN = "admin"
    TEACHER = "teacher"
    STUDENT = "student"


class AnalysisType(StrEnum):
    DOCUMENT = "document"
    CROSS_LINGUAL = "cross_lingual"
    CODE = "code"
    COMBINED = "combined"


class SubmissionStatus(StrEnum):
    UPLOADED = "uploaded"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=Role.STUDENT, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    submissions: Mapped[list["Submission"]] = relationship(back_populates="owner")


class Submission(TimestampMixin, Base):
    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    analysis_type: Mapped[str] = mapped_column(String(20), default=AnalysisType.DOCUMENT)
    language_hint: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default=SubmissionStatus.UPLOADED, index=True)
    error_message: Mapped[str | None] = mapped_column(Text)
    run_id: Mapped[str | None] = mapped_column(String(36), index=True)
    overall_score: Mapped[float | None] = mapped_column(Float)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processing_seconds: Mapped[float | None] = mapped_column(Float)
    followup_rounds: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[dict | None] = mapped_column(JSON)

    owner: Mapped[User] = relationship(back_populates="submissions")
    documents: Mapped[list["Document"]] = relationship(back_populates="submission", cascade="all, delete-orphan")
    code_files: Mapped[list["CodeSubmission"]] = relationship(back_populates="submission", cascade="all, delete-orphan")
    results: Mapped[list["SimilarityResult"]] = relationship(back_populates="submission", cascade="all, delete-orphan")
    agent_logs: Mapped[list["AgentLog"]] = relationship(back_populates="submission", cascade="all, delete-orphan")
    reports: Mapped[list["Report"]] = relationship(back_populates="submission", cascade="all, delete-orphan")


class DatasetSource(TimestampMixin, Base):
    __tablename__ = "dataset_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String(20))  # document | code
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    documents: Mapped[list["Document"]] = relationship(back_populates="dataset_source", cascade="all, delete-orphan")
    code_files: Mapped[list["CodeSubmission"]] = relationship(
        back_populates="dataset_source", cascade="all, delete-orphan"
    )


class Document(TimestampMixin, Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int | None] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), index=True)
    dataset_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("dataset_sources.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(500))
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    extension: Mapped[str] = mapped_column(String(10))
    size_bytes: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    detected_language: Mapped[str | None] = mapped_column(String(10), index=True)
    language_confidence: Mapped[float | None] = mapped_column(Float)
    language_details: Mapped[dict | None] = mapped_column(JSON)

    submission: Mapped[Submission | None] = relationship(back_populates="documents")
    dataset_source: Mapped[DatasetSource | None] = relationship(back_populates="documents")


class CodeSubmission(TimestampMixin, Base):
    __tablename__ = "code_submissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int | None] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), index=True)
    dataset_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("dataset_sources.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(500))
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    extension: Mapped[str] = mapped_column(String(10))
    size_bytes: Mapped[int] = mapped_column(Integer)
    language: Mapped[str] = mapped_column(String(20), index=True)
    source_code: Mapped[str] = mapped_column(Text)
    line_count: Mapped[int] = mapped_column(Integer, default=0)

    submission: Mapped[Submission | None] = relationship(back_populates="code_files")
    dataset_source: Mapped[DatasetSource | None] = relationship(back_populates="code_files")


class SimilarityResult(TimestampMixin, Base):
    __tablename__ = "similarity_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    code_submission_id: Mapped[int | None] = mapped_column(ForeignKey("code_submissions.id", ondelete="CASCADE"))
    result_type: Mapped[str] = mapped_column(String(20))  # document | code
    status: Mapped[str] = mapped_column(String(20), default="complete")
    semantic_score: Mapped[float | None] = mapped_column(Float)
    cross_lingual_score: Mapped[float | None] = mapped_column(Float)
    code_score: Mapped[float | None] = mapped_column(Float)
    max_similarity: Mapped[float | None] = mapped_column(Float)
    ai_verdict: Mapped[str | None] = mapped_column(String(30))
    engine: Mapped[str | None] = mapped_column(String(120))
    details: Mapped[dict | None] = mapped_column(JSON)
    explanation: Mapped[str | None] = mapped_column(Text)

    submission: Mapped[Submission] = relationship(back_populates="results")
    matches: Mapped[list["SimilarityMatch"]] = relationship(back_populates="result", cascade="all, delete-orphan")


class SimilarityMatch(TimestampMixin, Base):
    __tablename__ = "similarity_matches"

    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("similarity_results.id", ondelete="CASCADE"), index=True)
    match_type: Mapped[str] = mapped_column(String(30), index=True)
    similarity: Mapped[float] = mapped_column(Float)
    source_document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id", ondelete="SET NULL"))
    source_code_id: Mapped[int | None] = mapped_column(ForeignKey("code_submissions.id", ondelete="SET NULL"))
    source_label: Mapped[str] = mapped_column(String(255))
    query_text: Mapped[str] = mapped_column(Text)
    source_text: Mapped[str] = mapped_column(Text)
    query_language: Mapped[str | None] = mapped_column(String(20))
    source_language: Mapped[str | None] = mapped_column(String(20))
    query_span: Mapped[list | None] = mapped_column(JSON)
    source_span: Mapped[list | None] = mapped_column(JSON)
    evidence: Mapped[dict | None] = mapped_column(JSON)

    result: Mapped[SimilarityResult] = relationship(back_populates="matches")


class AgentLog(TimestampMixin, Base):
    __tablename__ = "agent_logs"
    __table_args__ = (Index("ix_agent_logs_submission_run", "submission_id", "run_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"))
    run_id: Mapped[str] = mapped_column(String(36))
    agent: Mapped[str] = mapped_column(String(30), index=True)
    task: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), index=True)
    message: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict | None] = mapped_column(JSON)
    duration_ms: Mapped[int | None] = mapped_column(Integer)

    submission: Mapped[Submission] = relationship(back_populates="agent_logs")


class Report(TimestampMixin, Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(String(36))
    file_path: Mapped[str] = mapped_column(String(500))
    file_size: Mapped[int] = mapped_column(Integer)
    summary: Mapped[dict | None] = mapped_column(JSON)

    submission: Mapped[Submission] = relationship(back_populates="reports")


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    resource_type: Mapped[str | None] = mapped_column(String(40))
    resource_id: Mapped[str | None] = mapped_column(String(40))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict | None] = mapped_column(JSON)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict | float | int | str | None] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
