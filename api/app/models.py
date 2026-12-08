import uuid

from sqlalchemy import Integer, Text, Uuid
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
