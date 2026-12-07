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


class SettingsRepository(Protocol):
    def get_settings(self) -> SettingsRecord | None:
        ...


class SQLAlchemySettingsRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get_settings(self) -> SettingsRecord | None:
        row = self._db.get(AppSettings, SETTINGS_ROW_ID)
        if row is None:
            return None
        return SettingsRecord(
            question_limit=row.question_limit,
            answer_time_seconds=row.answer_time_seconds,
            max_follow_ups=row.max_follow_ups,
        )


def get_settings_repository(db: Session = Depends(get_db)) -> SettingsRepository:
    return SQLAlchemySettingsRepository(db)
