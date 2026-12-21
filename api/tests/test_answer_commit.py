from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.models import InterviewTurn
from test_interviews import (
    CUSTOM_BODY, FakeQuestionGenerator, db_client, disable_evaluation, sqlite_session_factory,
)


@pytest.mark.parametrize("committed", [True, False], ids=["committed", "rolled-back"])
def test_replay_preserves_one_recording_after_connection_failure_during_commit(
    sqlite_session_factory, tmp_path, monkeypatch, committed
):
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    client = db_client(sqlite_session_factory, FakeQuestionGenerator())
    interview = client.post("/interviews", json=CUSTOM_BODY).json()
    disable_evaluation(sqlite_session_factory, interview["id"])
    question_id = interview["questions"][0]["id"]
    url = f"/interviews/{interview['id']}/questions/{question_id}/answer"
    data = {"endedBy": "button", "clientTurnId": str(uuid4()), "answerType": "normal"}
    audio = {"audio": ("recording.webm", b"recorded answer", "audio/webm")}
    commit = Session.commit

    def lose_acknowledgement(session):
        if committed:
            commit(session)
        raise ConnectionError("Commit acknowledgement lost")

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", lose_acknowledgement)
        assert client.post(url, data=data, files=audio).status_code == 500

    retry = client.post(url, data=data, files=audio)
    assert retry.status_code == 201
    assert len(list(tmp_path.iterdir())) == 1
    with sqlite_session_factory() as session:
        turn = session.get(InterviewTurn, UUID(retry.json()["turnId"]))
        assert (tmp_path / turn.audio_url).read_bytes() == b"recorded answer"


def test_failed_audio_write_can_be_retried_without_partial_turn(
    sqlite_session_factory, tmp_path, monkeypatch
):
    from app.routers import answers

    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    client = db_client(sqlite_session_factory, FakeQuestionGenerator())
    interview = client.post("/interviews", json=CUSTOM_BODY).json()
    disable_evaluation(sqlite_session_factory, interview["id"])
    question = interview["questions"][0]["id"]
    url = f"/interviews/{interview['id']}/questions/{question}/answer"
    data = {"endedBy": "button", "clientTurnId": str(uuid4()), "answerType": "normal"}
    audio = {"audio": ("recording.webm", b"recorded answer", "audio/webm")}

    def fail_after_partial_write(source, destination):
        destination.write(b"partial")
        raise OSError("Storage full")

    with monkeypatch.context() as patch:
        patch.setattr(answers, "copyfileobj", fail_after_partial_write)
        assert client.post(url, data=data, files=audio).status_code == 500

    assert list(tmp_path.iterdir()) == []
    retry = client.post(url, data=data, files=audio)
    assert retry.status_code == 201
    with sqlite_session_factory() as session:
        turn = session.get(InterviewTurn, UUID(retry.json()["turnId"]))
        assert (tmp_path / turn.audio_url).read_bytes() == b"recorded answer"
    assert len(list(tmp_path.iterdir())) == 1
