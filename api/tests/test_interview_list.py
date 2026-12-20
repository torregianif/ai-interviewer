from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import create_app
from app.models import Candidate, Interview, JudgmentInterview

ORIGIN = "http://localhost:5173"
OLDER_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
NEWER_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
OLDER_CANDIDATE_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
NEWER_CANDIDATE_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
OLDER_STARTED = datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc)
NEWER_STARTED = datetime(2026, 12, 2, 22, 0, tzinfo=timezone.utc)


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


def db_client(session_factory: sessionmaker[Session]) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app, raise_server_exceptions=False)


def add_interview(
    session: Session,
    *,
    interview_id: UUID,
    candidate_id: UUID,
    first_name: str,
    last_name: str,
    role_name: str,
    status: str,
    started_at: datetime,
) -> None:
    session.add(
        Candidate(
            id=candidate_id,
            first_name=first_name,
            last_name=last_name,
            email=f"{first_name.lower()}@example.com",
        )
    )
    session.flush()
    session.add(
        Interview(
            id=interview_id,
            candidate_id=candidate_id,
            role_name=role_name,
            source="bank",
            status=status,
            started_at=started_at,
            question_limit=2,
            answer_time_seconds=60,
            max_follow_ups=1,
        )
    )


def test_list_interviews_returns_empty_items(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    response = db_client(sqlite_session_factory).get(
        "/interviews", headers={"Origin": ORIGIN}
    )

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_list_interviews_returns_candidate_date_and_latest_evaluation(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    with sqlite_session_factory() as session:
        add_interview(
            session,
            interview_id=OLDER_ID,
            candidate_id=OLDER_CANDIDATE_ID,
            first_name="Ada",
            last_name="Lovelace",
            role_name="Data Scientist",
            status="completed",
            started_at=OLDER_STARTED,
        )
        add_interview(
            session,
            interview_id=NEWER_ID,
            candidate_id=NEWER_CANDIDATE_ID,
            first_name="Alan",
            last_name="Turing",
            role_name="Backend Developer",
            status="created",
            started_at=NEWER_STARTED,
        )
        session.flush()
        session.add_all(
            [
                JudgmentInterview(
                    id=uuid4(),
                    interview_id=OLDER_ID,
                    score=40,
                    summary="Earlier score",
                    model="test-model",
                    prompt_version="v1",
                    created_at=OLDER_STARTED + timedelta(hours=1),
                ),
                JudgmentInterview(
                    id=uuid4(),
                    interview_id=OLDER_ID,
                    score=72,
                    summary="Latest score",
                    model="test-model",
                    prompt_version="v1",
                    created_at=OLDER_STARTED + timedelta(hours=2),
                ),
            ]
        )
        session.commit()

    response = db_client(sqlite_session_factory).get("/interviews")

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["id"] for item in items] == [str(NEWER_ID), str(OLDER_ID)]
    assert items[0] == {
        "id": str(NEWER_ID),
        "candidateName": "Alan Turing",
        "roleName": "Backend Developer",
        "interviewDate": items[0]["interviewDate"],
        "status": "created",
        "evaluation": None,
    }
    assert items[0]["interviewDate"].startswith("2026-12-02T22:00:00")
    assert items[1]["candidateName"] == "Ada Lovelace"
    assert items[1]["roleName"] == "Data Scientist"
    assert items[1]["status"] == "completed"
    assert items[1]["evaluation"] == 72
    assert items[1]["interviewDate"].startswith("2026-12-01T15:00:00")


def test_list_interviews_registered_in_openapi() -> None:
    schema = create_app().openapi()
    post_op = schema["paths"]["/interviews"]["post"]
    get_op = schema["paths"]["/interviews"]["get"]

    assert "security" not in post_op
    assert "security" not in get_op
    assert get_op["operationId"] == "listInterviews"
    assert {"200", "500"} <= set(get_op["responses"])
