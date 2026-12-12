from collections.abc import Generator
from dataclasses import replace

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
    SettingsUpdate,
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


# --- PATCH /settings ---


class RecordingSettingsRepository:
    """Applies updates in memory and remembers what the router asked for."""

    def __init__(self, settings: SettingsRecord | None) -> None:
        self._settings = settings
        self.received: list[SettingsUpdate] = []

    def get_settings(self) -> SettingsRecord | None:
        return self._settings

    def update_settings(self, changes: SettingsUpdate) -> SettingsRecord | None:
        self.received.append(changes)
        if self._settings is None:
            return None
        self._settings = replace(
            self._settings,
            **{
                field: value
                for field, value in vars(changes).items()
                if value is not None
            },
        )
        return self._settings


class FailingUpdateSettingsRepository:
    def get_settings(self) -> SettingsRecord | None:
        raise RuntimeError("database connection lost")

    def update_settings(self, changes: SettingsUpdate) -> SettingsRecord | None:
        raise RuntimeError("database connection lost")


DEFAULT_SETTINGS = SettingsRecord(
    question_limit=10, answer_time_seconds=60, max_follow_ups=1
)


def client_with_repository(repository: object) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings_repository] = lambda: repository
    return TestClient(app, raise_server_exceptions=False)


def test_patch_settings_updates_all_fields() -> None:
    repository = RecordingSettingsRepository(DEFAULT_SETTINGS)

    response = client_with_repository(repository).patch(
        "/settings",
        json={"questionLimit": 8, "answerTimeSeconds": 90, "maxFollowUps": 2},
    )

    assert response.status_code == 200
    assert response.json() == {
        "questionLimit": 8,
        "answerTimeSeconds": 90,
        "maxFollowUps": 2,
    }
    assert repository.received == [
        SettingsUpdate(question_limit=8, answer_time_seconds=90, max_follow_ups=2)
    ]


def test_patch_settings_only_changes_fields_that_were_sent() -> None:
    repository = RecordingSettingsRepository(DEFAULT_SETTINGS)

    response = client_with_repository(repository).patch(
        "/settings", json={"answerTimeSeconds": 120}
    )

    assert response.status_code == 200
    assert response.json() == {
        "questionLimit": 10,
        "answerTimeSeconds": 120,
        "maxFollowUps": 1,
    }
    assert repository.received == [SettingsUpdate(answer_time_seconds=120)]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="empty-body"),
        pytest.param({"questionLimit": 0}, id="question-limit-below-min"),
        pytest.param({"questionLimit": 11}, id="question-limit-above-max"),
        pytest.param({"answerTimeSeconds": 14}, id="answer-time-below-min"),
        pytest.param({"answerTimeSeconds": 601}, id="answer-time-above-max"),
        pytest.param({"maxFollowUps": -1}, id="follow-ups-below-min"),
        pytest.param({"maxFollowUps": 4}, id="follow-ups-above-max"),
        pytest.param({"questionLimit": None}, id="null-value"),
        pytest.param({"questionLimit": "5"}, id="string-instead-of-int"),
        pytest.param({"questionLimit": 5.5}, id="float-instead-of-int"),
        pytest.param({"questionLimit": True}, id="bool-instead-of-int"),
        pytest.param({"question_limit": 5}, id="unknown-field"),
    ],
)
def test_patch_settings_rejects_invalid_body(body: dict[str, object]) -> None:
    repository = RecordingSettingsRepository(DEFAULT_SETTINGS)

    response = client_with_repository(repository).patch(
        "/settings", json=body, headers={"Origin": "http://localhost:5173"}
    )

    assert response.status_code == 422
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    payload = response.json()
    assert set(payload) == {"detail", "errorCode", "retryable"}
    assert payload["errorCode"] == "VALIDATION_ERROR"
    assert payload["retryable"] is False
    assert isinstance(payload["detail"], str) and payload["detail"]
    assert repository.received == []


@pytest.mark.parametrize(
    ("body", "expected_detail"),
    [
        pytest.param({}, "Provide at least one setting to change.", id="empty-body"),
        pytest.param(
            {"questionLimit": None},
            "questionLimit: Input should be a valid integer",
            id="null-value",
        ),
        pytest.param(
            {"questionLimit": 11},
            "questionLimit: Input should be less than or equal to 10",
            id="out-of-range",
        ),
    ],
)
def test_patch_settings_validation_error_names_the_problem(
    body: dict[str, object], expected_detail: str
) -> None:
    response = client_with_repository(
        RecordingSettingsRepository(DEFAULT_SETTINGS)
    ).patch("/settings", json=body)

    assert response.status_code == 422
    assert response.json()["detail"] == expected_detail


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"questionLimit": 1, "answerTimeSeconds": 15, "maxFollowUps": 0}, id="min"),
        pytest.param(
            {"questionLimit": 10, "answerTimeSeconds": 600, "maxFollowUps": 3}, id="max"
        ),
    ],
)
def test_patch_settings_accepts_range_limits(body: dict[str, int]) -> None:
    response = client_with_repository(
        RecordingSettingsRepository(DEFAULT_SETTINGS)
    ).patch("/settings", json=body)

    assert response.status_code == 200
    assert response.json() == body


def test_patch_settings_returns_not_configured_error_when_row_is_missing() -> None:
    response = client_with_repository(RecordingSettingsRepository(None)).patch(
        "/settings",
        json={"questionLimit": 5},
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 500
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.json() == {
        "detail": "Interview settings are not configured.",
        "errorCode": "SETTINGS_NOT_CONFIGURED",
        "retryable": False,
    }


def test_patch_settings_returns_standard_error_envelope_on_failure() -> None:
    response = client_with_repository(FailingUpdateSettingsRepository()).patch(
        "/settings",
        json={"questionLimit": 5},
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 500
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.json()["errorCode"] == "INTERNAL_ERROR"


def test_patch_settings_registered_in_openapi() -> None:
    schema = create_app().openapi()

    patch_op = schema["paths"]["/settings"]["patch"]
    assert patch_op["operationId"] == "updateSettings"
    assert "settings" in patch_op["tags"]
    assert {"200", "422", "500"} <= set(patch_op["responses"])
    for status in ("422", "500"):
        error_schema = patch_op["responses"][status]["content"]["application/json"]
        assert error_schema["schema"] == {"$ref": "#/components/schemas/ErrorResponse"}
    assert "HTTPValidationError" not in schema["components"]["schemas"]

    request_schema = schema["components"]["schemas"]["SettingsUpdateRequest"]
    assert set(request_schema["properties"]) == {
        "questionLimit",
        "answerTimeSeconds",
        "maxFollowUps",
    }
    assert "required" not in request_schema
    # Optional but never nullable: the contract must not offer null to clients.
    for field_schema in request_schema["properties"].values():
        assert field_schema["type"] == "integer"
        assert "anyOf" not in field_schema
        assert "default" not in field_schema


def test_patch_settings_integration_persists_partial_update(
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

    client = client_with_db(sqlite_session_factory)
    patch_response = client.patch(
        "/settings", json={"questionLimit": 6, "maxFollowUps": 0}
    )
    get_response = client.get("/settings")

    expected = {"questionLimit": 6, "answerTimeSeconds": 60, "maxFollowUps": 0}
    assert patch_response.status_code == 200
    assert patch_response.json() == expected
    assert get_response.json() == expected
    with sqlite_session_factory() as check_session:
        stored = check_session.get(AppSettings, SETTINGS_ROW_ID)
        assert stored is not None
        assert (stored.question_limit, stored.answer_time_seconds, stored.max_follow_ups) == (
            6,
            60,
            0,
        )


def test_patch_settings_integration_missing_row_creates_nothing(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    response = client_with_db(sqlite_session_factory).patch(
        "/settings", json={"questionLimit": 6}
    )

    assert response.status_code == 500
    assert response.json()["errorCode"] == "SETTINGS_NOT_CONFIGURED"
    with sqlite_session_factory() as check_session:
        assert check_session.get(AppSettings, SETTINGS_ROW_ID) is None


def test_patch_settings_reports_malformed_json_without_character_offset() -> None:
    repository = RecordingSettingsRepository(DEFAULT_SETTINGS)

    response = client_with_repository(repository).patch(
        "/settings",
        content='{"questionLimit": 5,',
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "The request body is not valid JSON.",
        "errorCode": "VALIDATION_ERROR",
        "retryable": False,
    }
    assert repository.received == []
