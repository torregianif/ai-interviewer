from unittest.mock import Mock

from local_llm import ProviderResponse

from evaluation import telemetry


MESSAGES = [
    {"role": "system", "content": "Evaluate the answer."},
    {"role": "user", "content": '{"answer":"Candidate answer."}'},
]


def test_evaluation_succeeds_when_prompt_token_estimation_fails(
    monkeypatch, caplog,
):
    request = Mock(return_value=ProviderResponse(
        content='{"score":2}',
        model="test-model",
        telemetry={"prompt_eval_count": 42, "eval_count": 7},
    ))
    monkeypatch.setattr(
        telemetry,
        "_message_usage",
        Mock(side_effect=ValueError("estimation failed")),
    )

    with telemetry.collect_trace() as trace:
        response, parsed = telemetry.evaluate_attempt(
            request,
            lambda content: content,
            MESSAGES,
            "test-v1",
        )

    assert parsed == response.content
    request.assert_called_once_with(MESSAGES)
    assert trace.attempts[0]["status"] == "succeeded"
    assert trace.attempts[0]["messages"] == []
    assert trace.attempts[0]["provider"] == {
        "prompt_eval_count": 42,
        "eval_count": 7,
    }
    assert "promptTokenEstimateDifference" not in trace.attempts[0]
    assert "Could not estimate prompt token usage" in caplog.text


def test_evaluation_succeeds_when_response_token_estimation_fails(
    monkeypatch, caplog,
):
    request = Mock(return_value=ProviderResponse(
        content='{"score":2}',
        model="test-model",
        telemetry={"prompt_eval_count": 42, "eval_count": 7},
    ))
    original_text_usage = telemetry._text_usage

    def fail_for_response(text):
        if text == '{"score":2}':
            raise ValueError("estimation failed")
        return original_text_usage(text)

    monkeypatch.setattr(telemetry, "_text_usage", fail_for_response)

    with telemetry.collect_trace() as trace:
        response, parsed = telemetry.evaluate_attempt(
            request,
            lambda content: content,
            MESSAGES,
            "test-v1",
        )

    assert parsed == response.content
    request.assert_called_once_with(MESSAGES)
    assert trace.attempts[0]["status"] == "succeeded"
    assert trace.attempts[0]["response"] is None
    assert trace.attempts[0]["provider"] == {
        "prompt_eval_count": 42,
        "eval_count": 7,
    }
    assert "promptTokenEstimateDifference" in trace.attempts[0]
    assert "Could not estimate response token usage" in caplog.text
