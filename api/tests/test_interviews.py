from collections.abc import Generator
from datetime import datetime, timezone
import json
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import create_app
from app.models import (
    AppSettings,
    BankQuestion,
    Candidate,
    Interview,
    InterviewQuestion,
    Role,
)
from app.repositories.interviews import (
    BankQuestionRecord,
    CreatedInterview,
    CreatedQuestion,
    NewInterview,
    get_interview_repository,
)
from app.repositories.roles import RoleRecord
from app.repositories.settings import (
    SETTINGS_ROW_ID,
    SettingsRecord,
    get_settings_repository,
)
from app.services import question_generation
from app.services.question_generation import (
    GeneratedQuestion,
    ModuleQuestionGenerator,
    get_question_generator,
)
from questions import GeneratedQuestion as ModuleGeneratedQuestion
from questions import service as questions_service
from questions.llm_provider import ProviderResponse

ORIGIN = "http://localhost:5173"
ROLE_ID = UUID("6b5dae9c-902c-4d6f-8172-be6f50718293")
DEFAULT_SETTINGS = SettingsRecord(
    question_limit=3, answer_time_seconds=90, max_follow_ups=2
)
CANDIDATE = {"firstName": "Ada", "lastName": "Lovelace", "email": "ada@example.com"}
PREDEFINED_BODY = {**CANDIDATE, "roleId": str(ROLE_ID)}
CUSTOM_BODY = {**CANDIDATE, "customRole": "Plumber", "skills": ["Leak detection"]}


# --- Test doubles ---


class FakeInterviewRepository:
    def __init__(
        self,
        roles: dict[UUID, str] | None = None,
        bank: dict[UUID, list[BankQuestionRecord]] | None = None,
    ) -> None:
        self._roles = roles or {}
        self._bank = bank or {}
        self.created: list[NewInterview] = []
        self.bank_requests: list[tuple[UUID, int]] = []
        self.read_transactions_ended = 0

    def find_role(self, role_id: UUID) -> RoleRecord | None:
        name = self._roles.get(role_id)
        return RoleRecord(id=role_id, name=name) if name else None

    def list_bank_questions(self, role_id: UUID, limit: int) -> list[BankQuestionRecord]:
        self.bank_requests.append((role_id, limit))
        return self._bank.get(role_id, [])[:limit]

    def end_read_transaction(self) -> None:
        self.read_transactions_ended += 1

    def create_interview(self, new: NewInterview) -> CreatedInterview:
        self.created.append(new)
        return CreatedInterview(
            id=uuid4(),
            candidate_id=uuid4(),
            answer_time_seconds=new.answer_time_seconds,
            max_follow_ups=new.max_follow_ups,
            questions=[
                CreatedQuestion(id=uuid4(), position=position, text=q.text)
                for position, q in enumerate(new.questions, start=1)
            ],
        )


class StubSettingsRepository:
    def __init__(self, settings: SettingsRecord | None) -> None:
        self._settings = settings

    def get_settings(self) -> SettingsRecord | None:
        return self._settings


class FakeQuestionGenerator:
    def __init__(
        self,
        questions: list[GeneratedQuestion] | None = None,
        error: Exception | None = None,
    ) -> None:
        self._questions = questions
        self._error = error
        self.calls: list[tuple[str, list[str], int]] = []

    def generate(self, role: str, skills: list[str], limit: int) -> list[GeneratedQuestion]:
        self.calls.append((role, skills, limit))
        if self._error is not None:
            raise self._error
        if self._questions is not None:
            return self._questions
        return [GeneratedQuestion(text=f"Question {i}", rubric=None) for i in range(1, limit + 1)]


def bank_questions(count: int) -> list[BankQuestionRecord]:
    return [
        BankQuestionRecord(text=f"Bank question {i}", rubric=f"Rubric {i}")
        for i in range(1, count + 1)
    ]


def build_client(
    repository: FakeInterviewRepository | None = None,
    settings: SettingsRecord | None = DEFAULT_SETTINGS,
    generator: FakeQuestionGenerator | None = None,
) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_interview_repository] = lambda: (
        repository or FakeInterviewRepository()
    )
    app.dependency_overrides[get_settings_repository] = lambda: StubSettingsRepository(
        settings
    )
    app.dependency_overrides[get_question_generator] = lambda: (
        generator or FakeQuestionGenerator()
    )
    return TestClient(app, raise_server_exceptions=False)


def assert_error(response, status_code: int, error_code: str, retryable: bool) -> None:
    assert response.status_code == status_code
    assert response.headers.get("access-control-allow-origin") == ORIGIN
    payload = response.json()
    assert payload["errorCode"] == error_code
    assert payload["retryable"] is retryable
    assert isinstance(payload["detail"], str) and payload["detail"]


# --- Predefined role ---


def test_create_interview_with_predefined_role_uses_bank_questions() -> None:
    repository = FakeInterviewRepository(
        roles={ROLE_ID: "Data Scientist"}, bank={ROLE_ID: bank_questions(5)}
    )

    response = build_client(repository).post("/interviews", json=PREDEFINED_BODY)

    assert response.status_code == 201
    payload = response.json()
    assert set(payload) == {
        "id",
        "candidateId",
        "answerTimeSeconds",
        "maxFollowUps",
        "questions",
    }
    assert payload["answerTimeSeconds"] == 90
    assert payload["maxFollowUps"] == 2
    assert [q["text"] for q in payload["questions"]] == [
        "Bank question 1",
        "Bank question 2",
        "Bank question 3",
    ]
    assert [q["position"] for q in payload["questions"]] == [1, 2, 3]
    for question in payload["questions"]:
        assert set(question) == {"id", "position", "text", "audioUrl"}

    assert repository.bank_requests == [(ROLE_ID, 3)]
    [created] = repository.created
    assert created.role_id == ROLE_ID
    assert created.role_name == "Data Scientist"
    assert created.skills is None
    assert created.source == "bank"
    assert created.status == "created"
    assert (created.question_limit, created.answer_time_seconds, created.max_follow_ups) == (
        3,
        90,
        2,
    )
    assert [q.rubric for q in created.questions] == ["Rubric 1", "Rubric 2", "Rubric 3"]
    assert {q.source for q in created.questions} == {"bank"}


def test_create_interview_trims_candidate_fields() -> None:
    repository = FakeInterviewRepository(
        roles={ROLE_ID: "Data Scientist"}, bank={ROLE_ID: bank_questions(1)}
    )

    response = build_client(repository).post(
        "/interviews",
        json={
            "firstName": "  Ada ",
            "lastName": " Lovelace  ",
            "email": " ada@example.com ",
            "roleId": str(ROLE_ID),
        },
    )

    assert response.status_code == 201
    [created] = repository.created
    assert (created.first_name, created.last_name, created.email) == (
        "Ada",
        "Lovelace",
        "ada@example.com",
    )


def test_create_interview_returns_404_for_unknown_role() -> None:
    repository = FakeInterviewRepository()

    response = build_client(repository).post(
        "/interviews", json=PREDEFINED_BODY, headers={"Origin": ORIGIN}
    )

    assert_error(response, 404, "ROLE_NOT_FOUND", retryable=False)
    assert repository.created == []


def test_create_interview_returns_409_when_role_has_no_bank_questions() -> None:
    repository = FakeInterviewRepository(roles={ROLE_ID: "Data Scientist"})

    response = build_client(repository).post(
        "/interviews", json=PREDEFINED_BODY, headers={"Origin": ORIGIN}
    )

    assert_error(response, 409, "ROLE_HAS_NO_QUESTIONS", retryable=False)
    assert repository.created == []


# --- Custom role ---


def test_create_interview_with_custom_role_uses_question_generator() -> None:
    repository = FakeInterviewRepository()
    generator = FakeQuestionGenerator()

    response = build_client(repository, generator=generator).post(
        "/interviews",
        json={**CANDIDATE, "customRole": "Plumber", "skills": ["Leak detection", "leak DETECTION", "Pipes"]},
    )

    assert response.status_code == 201
    assert [q["text"] for q in response.json()["questions"]] == [
        "Question 1",
        "Question 2",
        "Question 3",
    ]
    assert generator.calls == [("Plumber", ["Leak detection", "Pipes"], 3)]
    assert repository.read_transactions_ended == 1
    [created] = repository.created
    assert created.role_id is None
    assert created.role_name == "Plumber"
    assert json.loads(created.skills or "") == ["Leak detection", "Pipes"]
    assert created.source == "generated"
    assert {q.source for q in created.questions} == {"generated"}


def test_create_interview_with_custom_role_allows_no_skills() -> None:
    generator = FakeQuestionGenerator()

    response = build_client(generator=generator).post(
        "/interviews", json={**CANDIDATE, "customRole": "Plumber"}
    )

    assert response.status_code == 201
    assert generator.calls == [("Plumber", [], 3)]


def test_create_interview_always_generates_three_custom_role_questions() -> None:
    repository = FakeInterviewRepository()
    generator = FakeQuestionGenerator()
    settings = SettingsRecord(question_limit=25, answer_time_seconds=60, max_follow_ups=1)

    response = build_client(repository, settings=settings, generator=generator).post(
        "/interviews", json=CUSTOM_BODY
    )

    assert response.status_code == 201
    assert generator.calls[0][2] == 3
    assert len(response.json()["questions"]) == 3
    assert repository.created[0].question_limit == 3


def test_create_interview_drops_extra_and_blank_generated_questions() -> None:
    generator = FakeQuestionGenerator(
        questions=[
            GeneratedQuestion(text="  First  ", rubric="R1"),
            GeneratedQuestion(text="   ", rubric=None),
            GeneratedQuestion(text="Second", rubric=None),
            GeneratedQuestion(text="Third", rubric=None),
            GeneratedQuestion(text="Fourth", rubric=None),
        ]
    )
    repository = FakeInterviewRepository()

    response = build_client(repository, generator=generator).post(
        "/interviews", json=CUSTOM_BODY
    )

    assert response.status_code == 201
    assert [q["text"] for q in response.json()["questions"]] == [
        "First",
        "Second",
        "Third",
    ]
    assert repository.created[0].questions[0].rubric == "R1"


@pytest.mark.parametrize(
    "generator",
    [
        pytest.param(FakeQuestionGenerator(error=RuntimeError("LLM timeout")), id="generator-raises"),
        pytest.param(FakeQuestionGenerator(questions=[]), id="no-questions"),
        pytest.param(
            FakeQuestionGenerator(questions=[GeneratedQuestion(text=" ", rubric=None)]),
            id="only-blank-questions",
        ),
    ],
)
def test_create_interview_returns_503_when_generation_fails(
    generator: FakeQuestionGenerator,
) -> None:
    repository = FakeInterviewRepository()

    response = build_client(repository, generator=generator).post(
        "/interviews", json=CUSTOM_BODY, headers={"Origin": ORIGIN}
    )

    assert_error(response, 503, "QUESTION_GENERATION_FAILED", retryable=True)
    assert repository.created == []


def test_module_question_generator_calls_questions_module(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, list[str], int]] = []

    def fake_generate(role: str, skills: list[str], limit: int) -> list[ModuleGeneratedQuestion]:
        calls.append((role, skills, limit))
        return [
            ModuleGeneratedQuestion(
                competency="Leak diagnostics",
                text="How do you isolate a hidden water leak?",
                rubric="Checks meter and isolates shutoff valves.",
            ),
            ModuleGeneratedQuestion(
                competency="Pipe safety",
                text="When do you replace copper piping instead of patching it?",
                rubric="Assesses corrosion, pressure, and recurring pinhole leaks.",
            ),
        ]

    monkeypatch.setattr(question_generation, "generate_questions", fake_generate)

    questions = ModuleQuestionGenerator().generate("Plumber", ["Leak detection"], 2)

    assert calls == [("Plumber", ["Leak detection"], 2)]
    assert questions == [
        GeneratedQuestion(
            text="How do you isolate a hidden water leak?",
            rubric="Checks meter and isolates shutoff valves.",
        ),
        GeneratedQuestion(
            text="When do you replace copper piping instead of patching it?",
            rubric="Assesses corrosion, pressure, and recurring pinhole leaks.",
        ),
    ]


# --- Shared failures ---


def test_create_interview_returns_500_when_settings_are_missing() -> None:
    repository = FakeInterviewRepository(
        roles={ROLE_ID: "Data Scientist"}, bank={ROLE_ID: bank_questions(1)}
    )

    response = build_client(repository, settings=None).post(
        "/interviews", json=PREDEFINED_BODY, headers={"Origin": ORIGIN}
    )

    assert_error(response, 500, "SETTINGS_NOT_CONFIGURED", retryable=False)
    assert repository.created == []


def test_create_interview_returns_standard_error_when_database_fails() -> None:
    class FailingRepository(FakeInterviewRepository):
        def create_interview(self, new: NewInterview) -> CreatedInterview:
            raise RuntimeError("database connection lost")

    response = build_client(FailingRepository()).post(
        "/interviews", json=CUSTOM_BODY, headers={"Origin": ORIGIN}
    )

    assert_error(response, 500, "INTERNAL_ERROR", retryable=True)


# --- Request validation ---


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(CANDIDATE, id="no-role"),
        pytest.param({**CANDIDATE, "roleId": str(ROLE_ID), "customRole": "Plumber"}, id="both-roles"),
        pytest.param({**PREDEFINED_BODY, "skills": ["Python"]}, id="skills-with-role-id"),
        pytest.param({**PREDEFINED_BODY, "skills": []}, id="empty-skills-with-role-id"),
        pytest.param({**PREDEFINED_BODY, "roleId": "not-a-uuid"}, id="invalid-role-id"),
        pytest.param({**PREDEFINED_BODY, "firstName": "   "}, id="blank-first-name"),
        pytest.param({**PREDEFINED_BODY, "lastName": "x" * 81}, id="last-name-too-long"),
        pytest.param({**PREDEFINED_BODY, "email": "ada@example"}, id="invalid-email"),
        pytest.param({**PREDEFINED_BODY, "email": "a" * 245 + "@example.com"}, id="email-too-long"),
        pytest.param({**CANDIDATE, "customRole": " "}, id="blank-custom-role"),
        pytest.param({**CANDIDATE, "customRole": "x" * 81}, id="custom-role-too-long"),
        pytest.param({**CUSTOM_BODY, "skills": [f"Skill {i}" for i in range(13)]}, id="too-many-skills"),
        pytest.param({**CUSTOM_BODY, "skills": ["x" * 41]}, id="skill-too-long"),
        pytest.param({**CUSTOM_BODY, "skills": [" "]}, id="blank-skill"),
        pytest.param({**PREDEFINED_BODY, "phone": "123"}, id="unknown-field"),
        pytest.param({k: v for k, v in PREDEFINED_BODY.items() if k != "email"}, id="missing-email"),
    ],
)
def test_create_interview_rejects_invalid_body(body: dict[str, object]) -> None:
    repository = FakeInterviewRepository(
        roles={ROLE_ID: "Data Scientist"}, bank={ROLE_ID: bank_questions(3)}
    )
    generator = FakeQuestionGenerator()

    response = build_client(repository, generator=generator).post("/interviews", json=body)

    # TODO(PATCH /settings PR): once feat/api-patch-settings is merged into main,
    # also assert the shared envelope here: errorCode == "VALIDATION_ERROR",
    # retryable is False and the CORS header is present.
    assert response.status_code == 422
    assert repository.created == []
    assert generator.calls == []


def test_create_interview_registered_in_openapi() -> None:
    schema = create_app().openapi()

    post_op = schema["paths"]["/interviews"]["post"]
    assert post_op["operationId"] == "createInterview"
    assert "interviews" in post_op["tags"]
    assert {"201", "404", "409", "422", "500", "503"} <= set(post_op["responses"])
    response_schema = schema["components"]["schemas"]["CreateInterviewResponse"]
    assert set(response_schema["properties"]) == {
        "id",
        "candidateId",
        "answerTimeSeconds",
        "maxFollowUps",
        "questions",
    }
    question_schema = schema["components"]["schemas"]["InterviewQuestionItem"]
    assert set(question_schema["properties"]) == {"id", "position", "text", "audioUrl"}


# --- Integration Tests (FastAPI -> service -> SQLAlchemy repositories -> DB) ---


@pytest.fixture()
def sqlite_session_factory() -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    with factory() as seed_session:
        seed_session.add(
            AppSettings(
                id=SETTINGS_ROW_ID,
                question_limit=2,
                answer_time_seconds=60,
                max_follow_ups=1,
            )
        )
        seed_session.add(Role(id=ROLE_ID, name="Data Scientist"))
        seed_session.commit()
    try:
        yield factory
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def db_client(
    session_factory: sessionmaker[Session],
    generator: FakeQuestionGenerator | None = None,
) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    if generator is not None:
        app.dependency_overrides[get_question_generator] = lambda: generator
    return TestClient(app, raise_server_exceptions=False)


def row_counts(session_factory: sessionmaker[Session]) -> tuple[int, int, int]:
    with session_factory() as session:
        return tuple(
            session.scalar(select(func.count()).select_from(model)) or 0
            for model in (Candidate, Interview, InterviewQuestion)
        )


def test_create_interview_integration_persists_predefined_interview(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    with sqlite_session_factory() as session:
        session.add_all(
            [
                BankQuestion(id=uuid4(), role_id=ROLE_ID, position=2, text="Second", rubric="R2"),
                BankQuestion(id=uuid4(), role_id=ROLE_ID, position=1, text="First", rubric="R1"),
                BankQuestion(id=uuid4(), role_id=ROLE_ID, position=3, text="Third", rubric="R3"),
            ]
        )
        session.commit()

    before = datetime.now(timezone.utc)
    response = db_client(sqlite_session_factory).post("/interviews", json=PREDEFINED_BODY)
    after = datetime.now(timezone.utc)

    assert response.status_code == 201
    payload = response.json()
    assert [q["text"] for q in payload["questions"]] == ["First", "Second"]

    with sqlite_session_factory() as session:
        interview = session.get(Interview, UUID(payload["id"]))
        assert interview is not None
        assert interview.candidate_id == UUID(payload["candidateId"])
        assert interview.role_id == ROLE_ID
        assert interview.role_name == "Data Scientist"
        assert interview.source == "bank"
        assert interview.status == "created"
        assert interview.started_at is not None
        # SQLite strips timezone information from persisted datetimes.
        assert before <= interview.started_at.replace(tzinfo=timezone.utc) <= after
        assert (interview.question_limit, interview.answer_time_seconds, interview.max_follow_ups) == (
            2,
            60,
            1,
        )
        candidate = session.get(Candidate, interview.candidate_id)
        assert candidate is not None
        assert (candidate.first_name, candidate.last_name, candidate.email) == (
            "Ada",
            "Lovelace",
            "ada@example.com",
        )
        stored = session.scalars(
            select(InterviewQuestion)
            .where(InterviewQuestion.interview_id == interview.id)
            .order_by(InterviewQuestion.position)
        ).all()
        assert [(q.position, q.text, q.rubric, q.source) for q in stored] == [
            (1, "First", "R1", "bank"),
            (2, "Second", "R2", "bank"),
        ]
        assert [str(q.id) for q in stored] == [q["id"] for q in payload["questions"]]


def test_create_interview_integration_persists_custom_interview(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    before = datetime.now(timezone.utc)
    response = db_client(sqlite_session_factory, FakeQuestionGenerator()).post(
        "/interviews", json=CUSTOM_BODY
    )
    after = datetime.now(timezone.utc)

    assert response.status_code == 201
    with sqlite_session_factory() as session:
        interview = session.get(Interview, UUID(response.json()["id"]))
        assert interview is not None
        assert interview.role_id is None
        assert interview.role_name == "Plumber"
        assert json.loads(interview.skills or "") == ["Leak detection"]
        assert interview.source == "generated"
        assert interview.question_limit == 3
        assert interview.started_at is not None
        assert before <= interview.started_at.replace(tzinfo=timezone.utc) <= after
    # A custom role never becomes a predefined role.
    with sqlite_session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Role)) == 1
    assert row_counts(sqlite_session_factory) == (1, 1, 3)


def test_create_interview_integration_releases_connection_before_generation(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    sessions: list[Session] = []

    def override_get_db() -> Generator[Session, None, None]:
        session = sqlite_session_factory()
        sessions.append(session)
        try:
            yield session
        finally:
            session.close()

    class TransactionCheckingGenerator(FakeQuestionGenerator):
        def generate(self, role: str, skills: list[str], limit: int) -> list[GeneratedQuestion]:
            # Settings were already read on this session; the transaction must
            # be closed before the slow call starts.
            assert [s.in_transaction() for s in sessions] == [False]
            return super().generate(role, skills, limit)

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    generator = TransactionCheckingGenerator()
    app.dependency_overrides[get_question_generator] = lambda: generator
    response = TestClient(app, raise_server_exceptions=False).post(
        "/interviews", json=CUSTOM_BODY
    )

    assert response.status_code == 201
    assert row_counts(sqlite_session_factory) == (1, 1, 3)


def test_create_interview_integration_with_real_questions_module(
    sqlite_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = json.dumps(
        {
            "questions": [
                {
                    "competency": "Leak diagnostics",
                    "text": "How do you isolate a hidden water leak?",
                    "rubric": "Checks the meter and isolates valves.",
                },
                {
                    "competency": "Pipe safety",
                    "text": "When do you replace copper piping instead of patching it?",
                    "rubric": "Evaluates corrosion and recurring pinhole leaks.",
                },
                {
                    "competency": "Fixture repair",
                    "text": "How do you diagnose a running toilet?",
                    "rubric": "Checks the flapper, fill valve, and overflow tube.",
                },
            ]
        }
    )
    monkeypatch.setattr(
        questions_service,
        "request_generated_questions",
        lambda _messages, _expected_count: ProviderResponse(
            content=payload, model="qwen2.5:3b"
        ),
    )

    response = db_client(sqlite_session_factory).post("/interviews", json=CUSTOM_BODY)

    assert response.status_code == 201
    assert len(response.json()["questions"]) == 3
    with sqlite_session_factory() as session:
        stored = session.scalars(
            select(InterviewQuestion).order_by(InterviewQuestion.position.asc())
        ).all()
        assert [q.rubric for q in stored] == [
            "Checks the meter and isolates valves.",
            "Evaluates corrosion and recurring pinhole leaks.",
            "Checks the flapper, fill valve, and overflow tube.",
        ]


def test_create_interview_integration_writes_nothing_when_generation_fails(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    generator = FakeQuestionGenerator(error=RuntimeError("LLM timeout"))

    response = db_client(sqlite_session_factory, generator).post(
        "/interviews", json=CUSTOM_BODY
    )

    assert response.status_code == 503
    assert row_counts(sqlite_session_factory) == (0, 0, 0)


def test_create_interview_integration_writes_nothing_for_role_without_bank(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    response = db_client(sqlite_session_factory).post("/interviews", json=PREDEFINED_BODY)

    assert response.status_code == 409
    assert row_counts(sqlite_session_factory) == (0, 0, 0)


def test_create_interview_integration_rolls_back_when_a_write_fails(
    sqlite_session_factory: sessionmaker[Session],
) -> None:
    # 'other' violates the source CHECK constraint, so an insert fails after the
    # candidate was already flushed; the transaction must leave no rows behind.
    from app.services import interviews as interview_service

    original = interview_service.SOURCE_GENERATED
    interview_service.SOURCE_GENERATED = "other"
    try:
        response = db_client(sqlite_session_factory, FakeQuestionGenerator()).post(
            "/interviews", json=CUSTOM_BODY
        )
    finally:
        interview_service.SOURCE_GENERATED = original

    assert response.status_code == 500
    assert row_counts(sqlite_session_factory) == (0, 0, 0)


def disable_evaluation(
    session_factory: sessionmaker[Session], interview_id: str
) -> None:
    """Switch an interview to the legacy audio-only flow for transport/commit tests."""
    with session_factory() as session:
        session.get(Interview, UUID(interview_id)).evaluation_enabled = False
        session.commit()


def test_submit_answer_advances_once_and_replays(sqlite_session_factory, tmp_path, monkeypatch):
    from app.models import InterviewTurn

    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    client = db_client(sqlite_session_factory, FakeQuestionGenerator())
    interview = client.post("/interviews", json=CUSTOM_BODY).json()
    disable_evaluation(sqlite_session_factory, interview["id"])
    first, second, last = interview["questions"]
    base = f"/interviews/{interview['id']}/questions"
    key = str(uuid4())
    form = {"endedBy": "timer", "clientTurnId": key, "answerType": "normal"}
    files = {"audio": ("recording.webm", b"sample audio", "audio/webm;codecs=opus")}

    def post(question, **overrides):
        return client.post(f"{base}/{question['id']}/answer", data=form | overrides, files=files)

    assert post(second).status_code == 409
    assert post(first, answerType="follow_up_answer").status_code == 409
    response = post(first)
    assert response.status_code == 201
    assert response.json()["nextAction"] == {"audioUrl": f"/interviews/{interview['id']}/audio/turns/{response.json()['turnId']}", "action": "next-question", "question": second["text"]}
    assert post(first, clientTurnId=str(uuid4())).status_code == 409
    assert post(first, endedBy="button").status_code == 409
    assert post(second).status_code == 409
    assert post(second, endedBy="button", clientTurnId=str(uuid4())).json()["nextAction"]["action"] == "next-question"
    assert post(last, endedBy="button", clientTurnId=str(uuid4())).json()["nextAction"] == {
        "audioUrl": None, "action": "end", "question": None,
    }
    assert post(first).json() == response.json()
    assert len(list(tmp_path.iterdir())) == 3
    with sqlite_session_factory() as session:
        turn = session.get(InterviewTurn, UUID(response.json()["turnId"]))
        assert (turn.sequence, turn.kind, turn.speaker, turn.ended_by) == (1, "answer", "candidate", "timer")
        assert (tmp_path / turn.audio_url).read_bytes() == b"sample audio"


def test_answer_accepts_pending_follow_up(sqlite_session_factory, monkeypatch, tmp_path):
    from app.models import InterviewTurn

    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    client = db_client(sqlite_session_factory, FakeQuestionGenerator())
    interview = client.post("/interviews", json=CUSTOM_BODY).json()
    disable_evaluation(sqlite_session_factory, interview["id"])
    first, second, *_rest = interview["questions"]
    with sqlite_session_factory() as session:
        for sequence, speaker, kind in [(1, "candidate", "answer"), (2, "interviewer", "follow_up_question")]:
            session.add(InterviewTurn(id=uuid4(), interview_question_id=UUID(first["id"]),
                                      sequence=sequence, speaker=speaker, kind=kind))
        session.commit()
    url = f"/interviews/{interview['id']}/questions/{first['id']}/answer"
    form = {"endedBy": "button", "clientTurnId": str(uuid4()), "answerType": "follow_up_answer"}
    files = {"audio": ("a.ogg", b"sample", "audio/ogg")}
    assert client.post(url, json=form).status_code == 422
    assert client.post(url, data=form, files={"audio": ("a.txt", b"x", "text/plain")}).status_code == 415
    assert client.post(url, data=form, files={"audio": ("a.ogg", b"", "audio/ogg")}).status_code == 422
    assert client.post(url.replace(interview["id"], str(uuid4())), data=form, files=files).status_code == 404
    result = client.post(url, data=form, files=files)
    assert result.status_code == 201
    assert result.json()["nextAction"]["question"] == second["text"]
    with sqlite_session_factory() as session:
        turn = session.get(InterviewTurn, UUID(result.json()["turnId"]))
        assert (turn.sequence, turn.kind) == (3, "follow_up_answer")
