from collections.abc import Generator
from functools import lru_cache
import os

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def database_url() -> str:
    configured = os.environ.get("DATABASE_URL")
    if not configured:
        raise RuntimeError("DATABASE_URL environment variable is not set")
    return normalize_database_url(configured)


@lru_cache(maxsize=4)
def get_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def get_session_factory(url: str | None = None) -> sessionmaker[Session]:
    resolved_url = normalize_database_url(url) if url else database_url()
    return sessionmaker(
        bind=get_engine(resolved_url),
        autocommit=False,
        autoflush=False,
    )


def get_db() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
