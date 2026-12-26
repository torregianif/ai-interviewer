from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Interview, InterviewTurn
from test_interviews import (
    CUSTOM_BODY, FakeQuestionGenerator, db_client, disable_evaluation, sqlite_session_factory,
)


@pytest.mark.parametrize("answer_type", ["normal", "follow_up_answer"])
@pytest.mark.parametrize("commit_result", ["success", "confirmed-with-error", "rejected"])
def test_end_is_atomic_and_replayable(
    sqlite_session_factory, tmp_path, monkeypatch, answer_type, commit_result
):
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    client = db_client(sqlite_session_factory, FakeQuestionGenerator())
    interview = client.post("/interviews", json=CUSTOM_BODY).json()
    disable_evaluation(sqlite_session_factory, interview["id"])
    questions = interview["questions"]
    last = questions[-1]
    form = {"endedBy": "timer", "clientTurnId": str(uuid4()), "answerType": "normal"}
    files = {"audio": ("a.webm", b"recording", "audio/webm")}

    def url(question):
        return f"/interviews/{interview['id']}/questions/{question['id']}/answer"

    for question in questions[:-1]:
        assert client.post(url(question), data={**form, "clientTurnId": str(uuid4())}, files=files).json()["nextAction"]["action"] == "next-question"
    with sqlite_session_factory() as session:
        stored = session.get(Interview, UUID(interview["id"]))
        assert stored.status == "created"
        assert stored.ended_at is None
        if answer_type == "follow_up_answer":
            for sequence, speaker, kind in [(1, "candidate", "answer"), (2, "interviewer", "follow_up_question")]:
                session.add(InterviewTurn(
                    id=uuid4(), interview_question_id=UUID(last["id"]),
                    sequence=sequence, speaker=speaker, kind=kind,
                ))
            session.commit()

    form = {**form, "clientTurnId": str(uuid4()), "answerType": answer_type}
    commit = Session.commit

    def fail_commit(session):
        if commit_result == "confirmed-with-error":
            commit(session)
        raise ConnectionError("Commit failed")

    before = datetime.now(timezone.utc)
    with monkeypatch.context() as patch:
        if commit_result != "success":
            patch.setattr(Session, "commit", fail_commit)
        result = client.post(url(last), data=form, files=files)
    assert result.status_code == (201 if commit_result == "success" else 500)

    with sqlite_session_factory() as session:
        stored = session.get(Interview, UUID(interview["id"]))
        if commit_result == "rejected":
            assert stored.status == "created"
            assert stored.ended_at is None
        else:
            assert stored.status == "completed"
            assert stored.ended_at is not None

    retry = client.post(url(last), data=form, files=files)
    assert retry.status_code == 201
    assert retry.json()["nextAction"] == {"audioUrl": None, "action": "end", "question": None}
    with sqlite_session_factory() as session:
        stored = session.get(Interview, UUID(interview["id"]))
        ended_at = stored.ended_at
        assert stored.status == "completed"
        assert before <= ended_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc)
        turn = session.get(InterviewTurn, UUID(retry.json()["turnId"]))
        assert turn.next_action == "end"
    assert client.post(url(last), data=form, files=files).json() == retry.json()
    assert client.post(url(last), data={**form, "clientTurnId": str(uuid4())}, files=files).status_code == 409
    assert len(list(tmp_path.iterdir())) == len(questions)
    with sqlite_session_factory() as session:
        assert session.get(Interview, UUID(interview["id"])).ended_at == ended_at


@pytest.mark.parametrize("final", [False, True])
def test_replay_supports_legacy_action(sqlite_session_factory, tmp_path, monkeypatch, final):
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    client = db_client(sqlite_session_factory, FakeQuestionGenerator())
    interview = client.post("/interviews", json=CUSTOM_BODY).json()
    disable_evaluation(sqlite_session_factory, interview["id"])
    files = {"audio": ("a.webm", b"recording", "audio/webm")}
    questions = interview["questions"]
    for question in questions if final else questions[:1]:
        form = {"endedBy": "button", "clientTurnId": str(uuid4()), "answerType": "normal"}
        url = f"/interviews/{interview['id']}/questions/{question['id']}/answer"
        result = client.post(url, data=form, files=files)
        assert result.status_code == 201
    with sqlite_session_factory() as session:
        turn = session.scalar(select(InterviewTurn).where(InterviewTurn.client_turn_id == UUID(form["clientTurnId"])))
        turn.next_action = "next question"
        session.commit()
    assert client.post(url, data=form, files=files).json() == result.json()
