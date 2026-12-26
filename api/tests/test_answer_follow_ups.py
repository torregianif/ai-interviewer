from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.models import Interview, InterviewTurn
from app.services.follow_up_generation import get_follow_up_generator
from test_interviews import (
    CUSTOM_BODY, FakeQuestionGenerator, db_client, disable_evaluation, sqlite_session_factory,
)


class Generator:
    def __init__(self):
        self.calls = 0
        self.result = "Could you explain further?"

    def generate(self, question, rubric, answers, judgment, remaining):
        self.calls += 1
        assert remaining > 0
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.mark.parametrize("follow_up_limit", [0, 1, 2])
def test_last_question_generates_follow_ups_before_end(
    sqlite_session_factory, tmp_path, monkeypatch, follow_up_limit
):
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    client = db_client(sqlite_session_factory, FakeQuestionGenerator())
    interview = client.post("/interviews", json=CUSTOM_BODY).json()
    with sqlite_session_factory() as session:
        stored = session.get(Interview, UUID(interview["id"]))
        stored.max_follow_ups = follow_up_limit
        stored.evaluation_enabled = False
        session.commit()
    generator = Generator()
    client.app.dependency_overrides[get_follow_up_generator] = lambda: generator
    # First question: the generator explicitly declines.
    generator.result = None
    data = {"endedBy": "button", "answerType": "normal", "clientTurnId": str(uuid4())}
    files = {"audio": ("a.webm", b"recording", "audio/webm")}
    questions = interview["questions"]
    last = questions[-1]
    base = f"/interviews/{interview['id']}/questions"
    for question in questions[:-1]:
        assert client.post(
            f"{base}/{question['id']}/answer",
            data={**data, "clientTurnId": str(uuid4())},
            files=files,
        ).json()["nextAction"]["action"] == "next-question"
    generator.calls = 0
    generator.result = "Could you explain further?"
    url = f"{base}/{last['id']}/answer"
    for i in range(follow_up_limit + 1):
        data = {**data, "clientTurnId": str(uuid4()), "answerType": "normal" if i == 0 else "follow_up_answer"}
        response = client.post(url, data=data, files=files)
        assert response.status_code == 201
        expected = {"audioUrl": f"/interviews/{interview['id']}/audio/turns/{response.json()['turnId']}", "action": "followup", "question": generator.result} if i < follow_up_limit else {"audioUrl": None, "action": "end", "question": None}
        assert response.json()["nextAction"] == expected
        assert client.post(url, data=data, files=files).json() == response.json()
        with sqlite_session_factory() as session:
            stored = session.get(Interview, UUID(interview["id"]))
            assert (stored.ended_at is not None) == (i == follow_up_limit)
            assert stored.status == ("completed" if i == follow_up_limit else "created")
    assert generator.calls == follow_up_limit
    with sqlite_session_factory() as session:
        turns = session.scalars(select(InterviewTurn).where(
            InterviewTurn.interview_question_id == UUID(last["id"])
        ).order_by(InterviewTurn.sequence)).all()
        assert [t.sequence for t in turns] == list(range(1, 2 * follow_up_limit + 2))
        assert sum(t.kind == "follow_up_question" for t in turns) == follow_up_limit
        assert (tmp_path / turns[-1].audio_url).read_bytes() == b"recording"


@pytest.mark.parametrize("failure", [RuntimeError("Unavailable"), "", 42])
def test_generator_failure_keeps_answer_retryable(sqlite_session_factory, tmp_path, monkeypatch, failure):
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    client = db_client(sqlite_session_factory, FakeQuestionGenerator())
    interview = client.post("/interviews", json=CUSTOM_BODY).json()
    disable_evaluation(sqlite_session_factory, interview["id"])
    generator = Generator()
    generator.result = failure
    client.app.dependency_overrides[get_follow_up_generator] = lambda: generator
    first = interview["questions"][0]
    url = f"/interviews/{interview['id']}/questions/{first['id']}/answer"
    data = {"endedBy": "timer", "answerType": "normal", "clientTurnId": str(uuid4())}
    files = {"audio": ("a.webm", b"recording", "audio/webm")}
    response = client.post(url, data=data, files=files)
    assert response.status_code == 503
    assert response.json()["retryable"] is True
    assert [p.read_bytes() for p in tmp_path.iterdir()] == [b"recording"]
    with sqlite_session_factory() as session:
        assert session.scalar(select(InterviewTurn)) is None
        assert session.get(Interview, UUID(interview["id"])).ended_at is None
    generator.result = "Explain further"
    retry = client.post(url, data=data, files=files)
    assert retry.status_code == 201
    assert retry.json()["nextAction"]["action"] == "followup"
