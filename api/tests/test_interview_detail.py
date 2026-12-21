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
from app.models import (
    Candidate,
    Interview,
    InterviewQuestion,
    InterviewTurn,
    JudgmentInterview,
    JudgmentQuestion,
)

ORIGIN = "http://localhost:5173"
INTERVIEW_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
CANDIDATE_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
QUESTION_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
TURN_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")
STARTED = datetime(2026, 12, 2, 22, 0, tzinfo=timezone.utc)
MISSING_ID = UUID("99999999-9999-4999-8999-999999999999")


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


def seed_interview(
    session: Session,
    *,
    status: str = "completed",
    with_turns: bool = True,
) -> None:
    session.add(
        Candidate(
            id=CANDIDATE_ID,
            first_name="Ada",
            last_name="Lovelace",
            email="ada@example.com",
        )
    )
    session.flush()
    session.add(
        Interview(
            id=INTERVIEW_ID,
            candidate_id=CANDIDATE_ID,
            role_name="Data Scientist",
            source="bank",
            status=status,
            started_at=STARTED,
            question_limit=2,
            answer_time_seconds=60,
            max_follow_ups=1,
        )
    )
    session.flush()
    session.add(
        InterviewQuestion(
            id=QUESTION_ID,
            interview_id=INTERVIEW_ID,
            position=1,
            text="What is a hash map?",
            source="bank",
            rubric="Mentions keys and values.",
        )
    )
    if with_turns:
        session.flush()
        session.add(
            InterviewTurn(
                id=TURN_ID,
                interview_question_id=QUESTION_ID,
                sequence=1,
                speaker="candidate",
                kind="answer",
                transcript="A hash map stores values by key.",
                audio_url="answer.webm",
            )
        )


def test_get_interview_returns_candidate_turns_and_latest_judgments(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    with sqlite_session_factory() as session:
        seed_interview(session)
        session.flush()
        session.add_all(
            [
                JudgmentQuestion(
                    id=uuid4(),
                    interview_question_id=QUESTION_ID,
                    score=1,
                    summary="Earlier question score",
                    model="test-model",
                    prompt_version="v1",
                    created_at=STARTED + timedelta(hours=1),
                ),
                JudgmentQuestion(
                    id=uuid4(),
                    interview_question_id=QUESTION_ID,
                    score=2,
                    summary="Latest question score",
                    model="test-model",
                    prompt_version="v1",
                    created_at=STARTED + timedelta(hours=2),
                ),
                JudgmentInterview(
                    id=uuid4(),
                    interview_id=INTERVIEW_ID,
                    score=40,
                    summary="Earlier interview score",
                    model="test-model",
                    prompt_version="v1",
                    created_at=STARTED + timedelta(hours=1),
                ),
                JudgmentInterview(
                    id=uuid4(),
                    interview_id=INTERVIEW_ID,
                    score=72,
                    summary="Latest interview score",
                    model="judge-model",
                    prompt_version="v2",
                    created_at=STARTED + timedelta(hours=2),
                ),
            ]
        )
        session.commit()

    response = db_client(sqlite_session_factory).get(f"/interviews/{INTERVIEW_ID}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == str(INTERVIEW_ID)
    assert payload["candidateName"] == "Ada Lovelace"
    assert payload["email"] == "ada@example.com"
    assert payload["roleName"] == "Data Scientist"
    assert payload["status"] == "completed"
    assert payload["interviewDate"].startswith("2026-12-02T22:00:00")
    assert payload["evaluation"] == {
        "score": 72,
        "summary": "Latest interview score",
        "model": "judge-model",
        "promptVersion": "v2",
    }
    assert payload["questions"] == [
        {
            "id": str(QUESTION_ID),
            "position": 1,
            "text": "What is a hash map?",
            "audioUrl": f"/interviews/{INTERVIEW_ID}/audio/questions/{QUESTION_ID}",
            "evaluation": {"score": 2, "summary": "Latest question score"},
            "turns": [
                {
                    "id": str(TURN_ID),
                    "sequence": 1,
                    "speaker": "candidate",
                    "kind": "answer",
                    "transcript": "A hash map stores values by key.",
                    "audioUrl": f"/interviews/{INTERVIEW_ID}/turns/{TURN_ID}/audio",
                }
            ],
        }
    ]
    assert "rubric" not in payload["questions"][0]


def test_turn_recording_url_returns_the_audio_file(
    sqlite_session_factory: sessionmaker[Session],
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recording = b"recorded-answer"
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    (tmp_path / "answer.webm").write_bytes(recording)
    follow_up_id = uuid4()
    with sqlite_session_factory() as session:
        seed_interview(session)
        session.add(
            InterviewTurn(
                id=follow_up_id,
                interview_question_id=QUESTION_ID,
                sequence=2,
                speaker="interviewer",
                kind="follow_up_question",
                transcript="Can you give an example?",
            )
        )
        session.commit()

    client = db_client(sqlite_session_factory)
    detail = client.get(f"/interviews/{INTERVIEW_ID}")
    turns = detail.json()["questions"][0]["turns"]
    recorded = next(turn for turn in turns if turn["id"] == str(TURN_ID))
    follow_up = next(turn for turn in turns if turn["id"] == str(follow_up_id))
    expected_url = f"/interviews/{INTERVIEW_ID}/turns/{TURN_ID}/audio"

    assert recorded["audioUrl"] == expected_url
    assert follow_up["audioUrl"] is None

    played = client.get(expected_url)
    assert played.status_code == 200
    assert played.headers["content-type"] == "audio/webm"
    assert played.content == recording

    missing = client.get(f"/interviews/{MISSING_ID}/turns/{TURN_ID}/audio")
    assert missing.status_code == 404
    assert missing.json()["errorCode"] == "AUDIO_NOT_FOUND"


def test_get_interview_returns_null_evaluations_when_unscored(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    with sqlite_session_factory() as session:
        seed_interview(session, status="created", with_turns=False)
        session.commit()

    response = db_client(sqlite_session_factory).get(f"/interviews/{INTERVIEW_ID}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["evaluation"] is None
    assert payload["questions"][0]["evaluation"] is None
    assert payload["questions"][0]["turns"] == []


def test_get_interview_returns_404_for_unknown_id(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    response = db_client(sqlite_session_factory).get(
        f"/interviews/{MISSING_ID}", headers={"Origin": ORIGIN}
    )

    assert response.status_code == 404
    assert response.headers.get("access-control-allow-origin") == ORIGIN
    assert response.json() == {
        "detail": "Interview not found.",
        "errorCode": "INTERVIEW_NOT_FOUND",
        "retryable": False,
    }


def test_get_interview_registered_in_openapi() -> None:
    schema = create_app().openapi()
    get_op = schema["paths"]["/interviews/{interviewId}"]["get"]

    assert get_op["operationId"] == "getInterview"
    assert "security" not in get_op
    assert {"200", "404", "422", "500"} <= set(get_op["responses"])
    assert "/interviews/{interviewId}/results" in schema["paths"]
