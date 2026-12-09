"""SQLAlchemy mappings of tables owned by Prisma (db/prisma/schema.prisma).

Prisma creates and migrates these tables; keep names and types in sync with it.
"""

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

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
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    interview_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("interview.id"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    rubric: Mapped[str | None] = mapped_column(Text, nullable=True)
