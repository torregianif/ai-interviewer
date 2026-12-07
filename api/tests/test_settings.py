from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import create_app
from app.models import AppSettings
from app.repositories.settings import (
    SETTINGS_ROW_ID,
    SettingsRecord,
    get_settings_repository,
)


class StubSettingsRepository:
    def __init__(self, settings: SettingsRecord | None) -> None:
        self._settings = settings

    def get_settings(self) -> SettingsRecord | None:
        return self._settings


class FailingSettingsRepository:
    def get_settings(self) -> SettingsRecord | None:
        raise RuntimeError("database connection lost")


@pytest.fixture()
def sqlite_session_factory() -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    try:
        yield factory
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def client_with_db(session_factory: sessionmaker[Session]) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app, raise_server_exceptions=False)


# --- Unit Tests ---


def test_get_settings_returns_current_values() -> None:
    app = create_app()
    app.dependency_overrides[get_settings_repository] = lambda: StubSettingsRepository(
        SettingsRecord(question_limit=8, answer_time_seconds=90, max_follow_ups=2)
    )

    response = TestClient(app).get("/settings")

    assert response.status_code == 200
    assert response.json() == {
        "questionLimit": 8,
        "answerTimeSeconds": 90,
        "maxFollowUps": 2,
    }


def test_get_settings_returns_not_configured_error_when_row_is_missing() -> None:
    app = create_app()
    app.dependency_overrides[get_settings_repository] = lambda: StubSettingsRepository(
        None
    )

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/settings", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 500
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.json() == {
        "detail": "Interview settings are not configured.",
        "errorCode": "SETTINGS_NOT_CONFIGURED",
        "retryable": False,
    }


def test_get_settings_returns_standard_error_envelope_on_failure() -> None:
    app = create_app()
    app.dependency_overrides[get_settings_repository] = (
        lambda: FailingSettingsRepository()
    )

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/settings", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 500
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    payload = response.json()
    assert payload["errorCode"] == "INTERNAL_ERROR"
    assert isinstance(payload["detail"], str) and payload["detail"]


def test_get_settings_registered_in_openapi() -> None:
    schema = create_app().openapi()

    assert "/settings" in schema["paths"]
    get_op = schema["paths"]["/settings"]["get"]
    assert get_op["operationId"] == "getSettings"
    assert "settings" in get_op["tags"]
    assert "200" in get_op["responses"]
    assert "500" in get_op["responses"]
    assert "SettingsResponse" in schema["components"]["schemas"]


# --- Integration Tests (FastAPI -> SQLAlchemySettingsRepository -> DB) ---


def test_get_settings_integration_reads_seeded_row(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    with sqlite_session_factory() as seed_session:
        seed_session.add(
            AppSettings(
                id=SETTINGS_ROW_ID,
                question_limit=10,
                answer_time_seconds=60,
                max_follow_ups=1,
            )
        )
        seed_session.commit()

    response = client_with_db(sqlite_session_factory).get("/settings")

    assert response.status_code == 200
    assert response.json() == {
        "questionLimit": 10,
        "answerTimeSeconds": 60,
        "maxFollowUps": 1,
    }


def test_get_settings_integration_ignores_rows_other_than_the_singleton(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    # Postgres rejects id != 1 with a CHECK constraint; SQLite does not, so this
    # guards that the repository always reads the singleton row.
    with sqlite_session_factory() as seed_session:
        seed_session.add(
            AppSettings(id=2, question_limit=3, answer_time_seconds=30, max_follow_ups=0)
        )
        seed_session.commit()

    response = client_with_db(sqlite_session_factory).get("/settings")

    assert response.status_code == 500
    assert response.json()["errorCode"] == "SETTINGS_NOT_CONFIGURED"
