"""SQLAlchemy mappings of tables owned by Prisma (db/prisma/schema.prisma).

Prisma creates and migrates these tables; keep names and types in sync with it.
"""

from datetime import datetime
import uuid

from sqlalchemy import JSON, BigInteger, CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Role(Base):
    __tablename__ = "role"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)


class AppSettings(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    answer_time_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    max_follow_ups: Mapped[int] = mapped_column(Integer, nullable=False)


class BankQuestion(Base):
    __tablename__ = "bank_question"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    role_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("role.id"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    rubric: Mapped[str | None] = mapped_column(Text, nullable=True)


class Candidate(Base):
    __tablename__ = "candidate"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    first_name: Mapped[str] = mapped_column(Text, nullable=False)
    last_name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)


# Same CHECK constraints as the Prisma migration, so SQLite tests enforce them too.
SOURCE_CHECK = "source IN ('bank', 'generated')"


class Interview(Base):
    __tablename__ = "interview"
    __table_args__ = (CheckConstraint(SOURCE_CHECK, name="interview_source_check"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    evaluation_enabled: Mapped[bool] = mapped_column(default=True, nullable=False)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("candidate.id"), nullable=False
    )
    role_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("role.id"), nullable=True
    )
    role_name: Mapped[str] = mapped_column(Text, nullable=False)
    skills: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    question_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    answer_time_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    max_follow_ups: Mapped[int] = mapped_column(Integer, nullable=False)


class InterviewQuestion(Base):
    __tablename__ = "interview_question"
    __table_args__ = (
        CheckConstraint(SOURCE_CHECK, name="interview_question_source_check"),
        Index("interview_question_interview_position_idx", "interview_id", "position", "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    interview_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("interview.id"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    rubric: Mapped[str | None] = mapped_column(Text, nullable=True)


class InterviewTurn(Base):
    __tablename__ = "interview_turn"
    __table_args__ = (
        Index("interview_turn_question_sequence_idx", "interview_question_id", "sequence"),
        CheckConstraint("speaker IN ('interviewer', 'candidate')", name="interview_turn_speaker_check"),
        CheckConstraint(
            "kind IN ('question', 'answer', 'follow_up_question', 'follow_up_answer')",
            name="interview_turn_kind_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    interview_question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interview_question.id"))
    sequence: Mapped[int]
    speaker: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    transcript: Mapped[str | None] = mapped_column(Text)
    audio_url: Mapped[str | None] = mapped_column(Text)
    duration_seconds: Mapped[int | None]
    client_turn_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, unique=True)
    ended_by: Mapped[str | None] = mapped_column(Text)
    audio_sha256: Mapped[str | None] = mapped_column(Text)
    next_action: Mapped[str | None] = mapped_column(Text)
    next_question: Mapped[str | None] = mapped_column(Text)


class JudgmentQuestion(Base):
    __tablename__ = "judgment_question"
    __table_args__ = (
        CheckConstraint("score IN (0, 1, 2)", name="judgment_question_score_check"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    interview_question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("interview_question.id"), nullable=False
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class JudgmentInterview(Base):
    __tablename__ = "judgment_interview"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="judgment_interview_score_check"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    interview_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("interview.id"), nullable=False
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EvaluationMetric(Base):
    __tablename__ = "evaluation_metric"
    __table_args__ = (
        Index("evaluation_metric_interview_created_idx", "interview_id", "created_at", "id"),
        Index("evaluation_metric_submission_idx", "interview_id", "client_turn_id"),
        CheckConstraint("elapsed_us >= 0", name="evaluation_metric_elapsed_check"),
        CheckConstraint(
            "operation IN ('question', 'interview_summary')",
            name="evaluation_metric_operation_check",
        ),
        CheckConstraint(
            "status IN ('succeeded', 'validation_failed', 'provider_failed', 'input_failed', 'internal_error')",
            name="evaluation_metric_status_check",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    interview_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interview.id", ondelete="CASCADE"))
    question_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interview_question.id", ondelete="CASCADE"))
    client_turn_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    audio_sha256: Mapped[str] = mapped_column(Text)
    prior_turn_ids: Mapped[list[str]] = mapped_column(JSON)
    operation: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    elapsed_us: Mapped[int] = mapped_column(BigInteger)
    prompt_version: Mapped[str | None] = mapped_column(Text)
    input_error_code: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[list["EvaluationAttemptMetric"]] = relationship(
        cascade="all, delete-orphan", order_by="EvaluationAttemptMetric.number",
    )


class EvaluationAttemptMetric(Base):
    __tablename__ = "evaluation_attempt_metric"
    __table_args__ = (
        CheckConstraint("number > 0", name="evaluation_attempt_metric_number_check"),
    )

    evaluation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("evaluation_metric.id", ondelete="CASCADE"), primary_key=True,
    )
    number: Mapped[int] = mapped_column(Integer, primary_key=True)
    detail: Mapped[dict] = mapped_column(JSON)
