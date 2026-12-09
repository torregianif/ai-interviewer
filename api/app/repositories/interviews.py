from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol
import uuid

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BankQuestion, Candidate, Interview, InterviewQuestion, Role
from app.repositories.roles import RoleRecord


@dataclass(frozen=True)
class BankQuestionRecord:
    text: str
    rubric: str | None


@dataclass(frozen=True)
class NewQuestion:
    text: str
    rubric: str | None
    source: str


@dataclass(frozen=True)
class NewInterview:
    """Everything needed to create a candidate, an interview and its questions."""

    first_name: str
    last_name: str
    email: str
    role_id: uuid.UUID | None
    role_name: str
    skills: str | None
    source: str
    status: str
    question_limit: int
    answer_time_seconds: int
    max_follow_ups: int
    questions: list[NewQuestion]


@dataclass(frozen=True)
class CreatedQuestion:
    id: uuid.UUID
    position: int
    text: str


@dataclass(frozen=True)
class CreatedInterview:
    id: uuid.UUID
    candidate_id: uuid.UUID
    answer_time_seconds: int
    max_follow_ups: int
    questions: list[CreatedQuestion]


class InterviewRepository(Protocol):
    def find_role(self, role_id: uuid.UUID) -> RoleRecord | None:
        ...

    def list_bank_questions(
        self, role_id: uuid.UUID, limit: int
    ) -> list[BankQuestionRecord]:
        ...

    def end_read_transaction(self) -> None:
        ...

    def create_interview(self, new: NewInterview) -> CreatedInterview:
        ...


class SQLAlchemyInterviewRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def find_role(self, role_id: uuid.UUID) -> RoleRecord | None:
        role = self._db.get(Role, role_id)
        if role is None:
            return None
        return RoleRecord(id=role.id, name=role.name)

    def list_bank_questions(
        self, role_id: uuid.UUID, limit: int
    ) -> list[BankQuestionRecord]:
        stmt = (
            select(BankQuestion.text, BankQuestion.rubric)
            .where(BankQuestion.role_id == role_id)
            .order_by(BankQuestion.position.asc(), BankQuestion.id.asc())
            .limit(limit)
        )
        rows = self._db.execute(stmt).all()
        return [BankQuestionRecord(text=row.text, rubric=row.rubric) for row in rows]

    def end_read_transaction(self) -> None:
        """Give the connection back to the pool before a slow external call.

        Reads open a transaction that keeps a pooled connection checked out
        until it ends. Nothing has been written yet, so a rollback is safe. The
        request shares one session across repositories (get_db is cached per
        request), so this also ends the transaction opened by the settings read.
        """
        self._db.rollback()

    def create_interview(self, new: NewInterview) -> CreatedInterview:
        """Create the candidate, the interview and its questions in one transaction."""
        candidate = Candidate(
            id=uuid.uuid4(),
            first_name=new.first_name,
            last_name=new.last_name,
            email=new.email,
        )
        interview = Interview(
            id=uuid.uuid4(),
            candidate_id=candidate.id,
            role_id=new.role_id,
            role_name=new.role_name,
            skills=new.skills,
            source=new.source,
            status=new.status,
            started_at=datetime.now(timezone.utc),
            question_limit=new.question_limit,
            answer_time_seconds=new.answer_time_seconds,
            max_follow_ups=new.max_follow_ups,
        )
        questions = [
            InterviewQuestion(
                id=uuid.uuid4(),
                interview_id=interview.id,
                position=position,
                text=question.text,
                source=question.source,
                rubric=question.rubric,
            )
            for position, question in enumerate(new.questions, start=1)
        ]
        # Built before the commit: committing expires the ORM objects, and reading
        # them afterwards would reload every row from the database.
        created = CreatedInterview(
            id=interview.id,
            candidate_id=candidate.id,
            answer_time_seconds=new.answer_time_seconds,
            max_follow_ups=new.max_follow_ups,
            questions=[
                CreatedQuestion(id=q.id, position=q.position, text=q.text)
                for q in questions
            ],
        )
        try:
            # The models have no relationships, so flush parents first to keep
            # foreign keys valid on insert.
            self._db.add(candidate)
            self._db.flush()
            self._db.add(interview)
            self._db.flush()
            self._db.add_all(questions)
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise
        return created

def get_interview_repository(db: Session = Depends(get_db)) -> InterviewRepository:
    return SQLAlchemyInterviewRepository(db)
