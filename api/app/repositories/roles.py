from dataclasses import dataclass
from typing import Protocol
import uuid

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Role


@dataclass(frozen=True)
class RoleRecord:
    id: uuid.UUID
    name: str


class RoleRepository(Protocol):
    def list_roles(self) -> list[RoleRecord]:
        ...


class SQLAlchemyRoleRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def list_roles(self) -> list[RoleRecord]:
        stmt = select(Role.id, Role.name).order_by(Role.name.asc())
        rows = self._db.execute(stmt).all()
        return [RoleRecord(id=row.id, name=row.name) for row in rows]


def get_role_repository(db: Session = Depends(get_db)) -> RoleRepository:
    return SQLAlchemyRoleRepository(db)
