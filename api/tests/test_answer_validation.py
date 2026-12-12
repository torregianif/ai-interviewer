from uuid import uuid4

from fastapi.testclient import TestClient

from app import audio
from app.db import get_db
from app.main import create_app


def test_empty_recording_returns_a_field_validation_error():
    app = create_app()
    app.dependency_overrides[get_db] = lambda: None
    response = TestClient(app).post(
        f"/interviews/{uuid4()}/questions/{uuid4()}/answer",
        data={"endedBy": "button", "clientTurnId": str(uuid4()), "answerType": "normal"},
        files={"audio": ("recording.webm", b"", "audio/webm")},
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "audio: Audio file is empty.",
        "errorCode": "VALIDATION_ERROR",
        "retryable": False,
    }


def test_chunked_multipart_limit_applies_before_form_validation(monkeypatch):
    monkeypatch.setattr(audio, "MAX_MULTIPART_BYTES", 1024)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: None
    # No audio part: without the receipt limit, FastAPI would return 422.
    chunks = (
        b'--answer\r\nContent-Disposition: form-data; name="unused"\r\n\r\n',
        b"x" * 1024,
        b"\r\n--answer--\r\n",
    )
    response = TestClient(app).post(
        f"/interviews/{uuid4()}/questions/{uuid4()}/answer",
        content=iter(chunks),
        headers={"Content-Type": "multipart/form-data; boundary=answer"},
    )

    assert "content-length" not in response.request.headers
    assert response.status_code == 413
    assert response.json()["errorCode"] == "AUDIO_TOO_LARGE"
