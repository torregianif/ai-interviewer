import json
import runpy
from io import BytesIO
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

import pytest
from evaluation.ollama_provider import QUESTION_JUDGMENT_SCHEMA
from evaluation.prompts import QUESTION_EVALUATION_PROMPT, QUESTION_PROMPT_VERSION
from evaluation.telemetry import collect_trace

from app import warmup

URL = "http://host.docker.internal:11434"
MODEL = "qwen2.5:3b"


def response(**data):
    return BytesIO(json.dumps(data).encode())


def judgment(model=MODEL, content='{"score":0,"summary":"synthetic"}', **metrics):
    return response(model=model, message={"content": content}, **metrics)


@pytest.fixture
def ollama(monkeypatch):
    monkeypatch.setenv("EVALUATION_BASE_URL", URL + "/")
    monkeypatch.setenv("EVALUATION_MODEL", MODEL)
    monkeypatch.setenv("EVALUATION_NUM_CTX", "8192")
    monkeypatch.setenv("EVALUATION_TEMPERATURE", "0")
    monkeypatch.setenv("EVALUATION_NUM_PREDICT", "512")
    server = Mock()
    monkeypatch.setattr(warmup, "urlopen", server)
    monkeypatch.setattr("local_llm.service.urlopen", server)
    return server


@pytest.mark.parametrize("args, case", [([], warmup.WARMUP), (["--probe"], warmup.PROBE)])
def test_uses_real_p1_and_keeps_telemetry_local(ollama, capsys, args, case):
    ollama.side_effect = [
        response(models=[]),
        judgment(
            load_duration=7_000_000,
            prompt_eval_cached_count=10,
            prompt_eval_count=25,
            eval_count=9,
        ),
        response(models=[{"model": MODEL}]),
    ]
    with collect_trace() as outer:
        assert warmup.main(args) == 0
    assert not outer.attempts
    before, chat, after = ollama.call_args_list
    assert before.args == after.args == (URL + "/api/ps",)
    request = chat.args[0]
    assert request.full_url == URL + "/api/chat"
    body = json.loads(request.data)
    assert body["model"] == MODEL
    assert body["options"]["num_ctx"] == 8192
    assert body["format"] == QUESTION_JUDGMENT_SCHEMA
    system, user = body["messages"]
    assert system["content"] == QUESTION_EVALUATION_PROMPT
    question, rubric, answer = case
    assert json.loads(user["content"]) == {
        "question": question,
        "rubric": rubric,
        "answers": [answer],
    }
    out = capsys.readouterr().out
    assert URL in out and QUESTION_PROMPT_VERSION in out
    assert "loaded before: False" in out and "last load 0.007s" in out
    assert "cached 10 | prompt 25" in out and "output 9 tokens" in out
    assert answer not in out and "synthetic" not in out


def test_already_loaded_retries_and_missing_counters(ollama, monkeypatch, capsys):
    monkeypatch.setenv("EVALUATION_KEEP_ALIVE_MINUTES", "60")
    monkeypatch.setenv("EVALUATION_MODEL", "custom")
    ollama.side_effect = [
        response(models=[None, {"name": "custom:latest"}]),
        judgment(model="custom", content="invalid"),
        judgment(model="custom:latest"),
        response(models=[{"name": "custom:latest"}]),
    ]
    assert warmup.main([]) == 0
    out = capsys.readouterr().out
    for chat in ollama.call_args_list[1:3]:
        assert json.loads(chat.args[0].data)["keep_alive"] == "60m"
    assert "loaded before: True" in out and "attempts 2" in out
    assert "last load n/a" in out and "cached n/a | prompt n/a" in out


@pytest.mark.parametrize("replies, hint", [
    ([URLError("unreachable")], "/api/ps"),
    ([response(models=None)], "/api/ps"),
    ([response(models=[]), URLError("not found")], "ollama pull"),
    ([response(models=[]), judgment(content="bad"), judgment(content="bad")], "invalid judgment"),
    ([response(models=[]), judgment(model="other")], "expected"),
    ([response(models=[]), judgment(), response(models=[{"name": "other"}])], "expected"),
])
def test_reports_warmup_error(ollama, capsys, replies, hint):
    ollama.side_effect = replies
    assert warmup.main([]) == 1
    captured = capsys.readouterr()
    assert hint in captured.err.lower()
    assert "complete" not in captured.out


def test_rejects_credentials_without_logging_them(ollama, monkeypatch, capsys):
    monkeypatch.setenv("EVALUATION_BASE_URL", "http://name:secret@localhost:11434")
    assert warmup.main([]) == 1
    ollama.assert_not_called()
    captured = capsys.readouterr()
    assert "secret" not in captured.out + captured.err


def test_cli_exits_nonzero_when_server_is_offline(monkeypatch):
    monkeypatch.setattr("sys.argv", ["app.warmup"])
    monkeypatch.setenv("EVALUATION_BASE_URL", URL)
    monkeypatch.setattr("urllib.request.urlopen", Mock(side_effect=URLError("offline")))
    with pytest.raises(SystemExit) as result:
        runpy.run_path(warmup.__file__, run_name="__main__")
    assert result.value.code == 1


@pytest.mark.parametrize("failure", [TimeoutError(), URLError(ConnectionResetError())])
def test_post_check_retries_only_status(ollama, monkeypatch, capsys, failure):
    monkeypatch.setattr(warmup, "sleep", Mock())
    ollama.side_effect = [
        response(models=[{"model": MODEL}]),
        judgment(),
        failure,
        response(models=[{"model": MODEL}]),
    ]
    assert warmup.main([]) == 0
    before, chat, after, retry = ollama.call_args_list
    assert before == after == retry
    assert chat.args[0].full_url == URL + "/api/chat"
    captured = capsys.readouterr()
    assert "GET /api/ps after P1" in captured.err and "retrying once" in captured.err
    assert "attempts 1" in captured.out


def test_persistent_timeout_fails_after_one_retry(ollama, monkeypatch, capsys):
    monkeypatch.setattr(warmup, "sleep", Mock())
    ollama.side_effect = [TimeoutError(), URLError(TimeoutError("private"))]
    assert warmup.main([]) == 1
    assert ollama.call_count == 2
    error = capsys.readouterr().err
    assert "failed | GET /api/ps before P1 | TimeoutError" in error
    assert "private" not in error


def test_post_check_http_error_does_not_retry_or_log_body(ollama, capsys):
    ollama.side_effect = [
        response(models=[]), judgment(), HTTPError(URL, 403, "private", {}, None),
    ]
    assert warmup.main([]) == 1
    assert ollama.call_count == 3
    error = capsys.readouterr().err
    assert "GET /api/ps after P1" in error and "HTTP 403" in error
    assert "private" not in error
