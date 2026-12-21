from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol
import uuid

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    BankQuestion,
    Candidate,
    Interview,
    InterviewQuestion,
    InterviewTurn,
    JudgmentInterview,
    JudgmentQuestion,
    Role,
)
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


@dataclass(frozen=True)
class InterviewListRecord:
    id: uuid.UUID
    candidate_name: str
    role_name: str
    interview_date: datetime | None
    status: str
    evaluation: int | None


@dataclass(frozen=True)
class InterviewTurnRecord:
    id: uuid.UUID
    sequence: int
    speaker: str
    kind: str
    transcript: str | None
    audio_url: str | None


@dataclass(frozen=True)
class QuestionJudgmentRecord:
    score: int
    summary: str


@dataclass(frozen=True)
class InterviewJudgmentRecord:
    score: int
    summary: str
    model: str
    prompt_version: str


@dataclass(frozen=True)
class InterviewQuestionDetailRecord:
    id: uuid.UUID
    position: int
    text: str
    evaluation: QuestionJudgmentRecord | None
    turns: list[InterviewTurnRecord]


@dataclass(frozen=True)
class InterviewDetailRecord:
    id: uuid.UUID
    candidate_name: str
    email: str
    role_name: str
    interview_date: datetime | None
    status: str
    evaluation: InterviewJudgmentRecord | None
    questions: list[InterviewQuestionDetailRecord]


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

    def list_interviews(self) -> list[InterviewListRecord]:
        ...

    def get_interview(self, interview_id: uuid.UUID) -> InterviewDetailRecord | None:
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

    def list_interviews(self) -> list[InterviewListRecord]:
        rows = self._db.execute(
            select(Interview, Candidate)
            .join(Candidate, Candidate.id == Interview.candidate_id)
            .order_by(Interview.started_at.desc(), Interview.id.desc())
        ).all()
        judgments = self._db.scalars(
            select(JudgmentInterview).order_by(
                JudgmentInterview.created_at.desc(),
                JudgmentInterview.id.desc(),
            )
        ).all()
        latest_scores: dict[uuid.UUID, int] = {}
        for judgment in judgments:
            latest_scores.setdefault(judgment.interview_id, judgment.score)
        return [
            InterviewListRecord(
                id=interview.id,
                candidate_name=f"{candidate.first_name} {candidate.last_name}",
                role_name=interview.role_name,
                interview_date=interview.started_at,
                status=interview.status,
                evaluation=latest_scores.get(interview.id),
            )
            for interview, candidate in rows
        ]

    def get_interview(self, interview_id: uuid.UUID) -> InterviewDetailRecord | None:
        row = self._db.execute(
            select(Interview, Candidate)
            .join(Candidate, Candidate.id == Interview.candidate_id)
            .where(Interview.id == interview_id)
        ).first()
        if row is None:
            return None
        interview, candidate = row
        questions = self._db.scalars(
            select(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview_id)
            .order_by(InterviewQuestion.position.asc(), InterviewQuestion.id.asc())
        ).all()
        turns = self._db.scalars(
            select(InterviewTurn)
            .join(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview_id)
            .order_by(InterviewTurn.sequence.asc(), InterviewTurn.id.asc())
        ).all()
        question_judgments = self._db.scalars(
            select(JudgmentQuestion)
            .join(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview_id)
            .order_by(
                JudgmentQuestion.created_at.desc(), JudgmentQuestion.id.desc()
            )
        ).all()
        latest_question: dict[uuid.UUID, QuestionJudgmentRecord] = {}
        for judgment in question_judgments:
            latest_question.setdefault(
                judgment.interview_question_id,
                QuestionJudgmentRecord(
                    score=judgment.score, summary=judgment.summary
                ),
            )
        turns_by_question: dict[uuid.UUID, list[InterviewTurnRecord]] = {}
        for turn in turns:
            turns_by_question.setdefault(turn.interview_question_id, []).append(
                InterviewTurnRecord(
                    id=turn.id,
                    sequence=turn.sequence,
                    speaker=turn.speaker,
                    kind=turn.kind,
                    transcript=turn.transcript,
                    audio_url=turn.audio_url,
                )
            )
        interview_judgment = self._db.scalar(
            select(JudgmentInterview)
            .where(JudgmentInterview.interview_id == interview_id)
            .order_by(
                JudgmentInterview.created_at.desc(), JudgmentInterview.id.desc()
            )
            .limit(1)
        )
        evaluation = None
        if interview_judgment is not None:
            evaluation = InterviewJudgmentRecord(
                score=interview_judgment.score,
                summary=interview_judgment.summary,
                model=interview_judgment.model,
                prompt_version=interview_judgment.prompt_version,
            )
        return InterviewDetailRecord(
            id=interview.id,
            candidate_name=f"{candidate.first_name} {candidate.last_name}",
            email=candidate.email,
            role_name=interview.role_name,
            interview_date=interview.started_at,
            status=interview.status,
            evaluation=evaluation,
            questions=[
                InterviewQuestionDetailRecord(
                    id=question.id,
                    position=question.position,
                    text=question.text,
                    evaluation=latest_question.get(question.id),
                    turns=turns_by_question.get(question.id, []),
                )
                for question in questions
            ],
        )


def get_interview_repository(db: Session = Depends(get_db)) -> InterviewRepository:
    return SQLAlchemyInterviewRepository(db)
