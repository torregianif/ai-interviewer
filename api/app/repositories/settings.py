from dataclasses import dataclass
from typing import Protocol

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AppSettings

# The app_settings table only allows id = 1 (CHECK constraint in the Prisma migration).
SETTINGS_ROW_ID = 1


@dataclass(frozen=True)
class SettingsRecord:
    question_limit: int
    answer_time_seconds: int
    max_follow_ups: int


@dataclass(frozen=True)
class SettingsUpdate:
    """Partial update: a field left as None keeps its stored value."""

    question_limit: int | None = None
    answer_time_seconds: int | None = None
    max_follow_ups: int | None = None


class SettingsRepository(Protocol):
    def get_settings(self) -> SettingsRecord | None:
        ...

    def update_settings(self, changes: SettingsUpdate) -> SettingsRecord | None:
        ...


def to_record(row: AppSettings) -> SettingsRecord:
    return SettingsRecord(
        question_limit=row.question_limit,
        answer_time_seconds=row.answer_time_seconds,
        max_follow_ups=row.max_follow_ups,
    )


class SQLAlchemySettingsRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_settings(self) -> SettingsRecord | None:
        row = self._db.get(AppSettings, SETTINGS_ROW_ID)
        if row is None:
            return None
        return to_record(row)

    def update_settings(self, changes: SettingsUpdate) -> SettingsRecord | None:
        row = self._db.get(AppSettings, SETTINGS_ROW_ID)
        if row is None:
            return None
        if changes.question_limit is not None:
            row.question_limit = changes.question_limit
        if changes.answer_time_seconds is not None:
            row.answer_time_seconds = changes.answer_time_seconds
        if changes.max_follow_ups is not None:
            row.max_follow_ups = changes.max_follow_ups
        self._db.commit()
        return to_record(row)


def get_settings_repository(db: Session = Depends(get_db)) -> SettingsRepository:
    return SQLAlchemySettingsRepository(db)
