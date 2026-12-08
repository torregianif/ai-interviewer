from collections.abc import Generator
from uuid import UUID

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db, normalize_database_url
from app.main import create_app
from app.models import Role
from app.repositories.roles import RoleRecord, get_role_repository


class StubRoleRepository:
    def __init__(self, roles: list[RoleRecord]) -> None:
        self._roles = roles

    def list_roles(self) -> list[RoleRecord]:
        return list(self._roles)


class FailingRoleRepository:
    def list_roles(self) -> list[RoleRecord]:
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


# --- Unit Tests ---


def test_get_roles_returns_seeded_roles() -> None:
    app = create_app()
    role_1 = UUID("a1b2c3d4-0001-4000-8000-000000000001")
    role_2 = UUID("a1b2c3d4-0002-4000-8000-000000000002")
    app.dependency_overrides[get_role_repository] = lambda: StubRoleRepository(
        [
            RoleRecord(id=role_2, name="Data Scientist"),
            RoleRecord(id=role_1, name="ML Engineer"),
        ]
    )

    client = TestClient(app)
    response = client.get("/roles")

    assert response.status_code == 200
    payload = response.json()
    assert payload == {
        "items": [
            {"id": str(role_2), "name": "Data Scientist"},
            {"id": str(role_1), "name": "ML Engineer"},
        ]
    }
    for item in payload["items"]:
        assert set(item.keys()) == {"id", "name"}


def test_get_roles_returns_empty_list_when_unseeded() -> None:
    app = create_app()
    app.dependency_overrides[get_role_repository] = lambda: StubRoleRepository([])

    client = TestClient(app)
    response = client.get("/roles")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_get_roles_returns_standard_error_envelope_on_failure() -> None:
    app = create_app()
    app.dependency_overrides[get_role_repository] = lambda: FailingRoleRepository()

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/roles", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 500
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.headers.get("access-control-allow-credentials") == "true"
    payload = response.json()
    assert payload["errorCode"] == "INTERNAL_ERROR"
    assert payload["retryable"] is True
    assert isinstance(payload["detail"], str) and payload["detail"]


def test_get_roles_registered_in_openapi() -> None:
    app = create_app()
    schema = app.openapi()

    assert "/roles" in schema["paths"]
    get_op = schema["paths"]["/roles"]["get"]
    assert get_op["operationId"] == "getRoles"
    assert "roles" in get_op["tags"]
    assert "200" in get_op["responses"]
    assert "500" in get_op["responses"]
    assert "RoleListResponse" in schema["components"]["schemas"]
    assert "RoleItem" in schema["components"]["schemas"]
    assert "ErrorResponse" in schema["components"]["schemas"]


def test_normalize_database_url_uses_psycopg_driver() -> None:
    assert (
        normalize_database_url("postgresql://user:pass@localhost:5432/db")
        == "postgresql+psycopg://user:pass@localhost:5432/db"
    )
    assert (
        normalize_database_url("postgres://user:pass@localhost:5432/db")
        == "postgresql+psycopg://user:pass@localhost:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@localhost:5432/db")
        == "postgresql+psycopg://user:pass@localhost:5432/db"
    )


# --- Integration Tests (FastAPI -> SQLAlchemyRoleRepository -> DB) ---


def test_get_roles_integration_orders_alphabetically(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    ml_id = UUID("a1b2c3d4-0001-4000-8000-000000000001")
    be_id = UUID("a1b2c3d4-0002-4000-8000-000000000002")
    ds_id = UUID("a1b2c3d4-0003-4000-8000-000000000003")

    with sqlite_session_factory() as seed_session:
        seed_session.add_all(
            [
                Role(id=ml_id, name="ML Engineer"),
                Role(id=be_id, name="Backend Engineer"),
                Role(id=ds_id, name="Data Scientist"),
            ]
        )
        seed_session.commit()

    def override_get_db() -> Generator[Session, None, None]:
        session = sqlite_session_factory()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(app)
    response = client.get("/roles")

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {"id": str(be_id), "name": "Backend Engineer"},
            {"id": str(ds_id), "name": "Data Scientist"},
            {"id": str(ml_id), "name": "ML Engineer"},
        ]
    }


def test_get_roles_integration_empty_database(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    def override_get_db() -> Generator[Session, None, None]:
        session = sqlite_session_factory()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(app)
    response = client.get("/roles")

    assert response.status_code == 200
    assert response.json() == {"items": []}
