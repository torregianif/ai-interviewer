import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from evaluation import EvaluationProviderError
from evaluation import service as evaluation_service
from evaluation.interview_prompts import INTERVIEW_SUMMARY_PROMPT_VERSION
from evaluation.ollama_provider import ProviderResponse
from evaluation.prompts import QUESTION_PROMPT_VERSION
from speech import SpeechProviderError

from app.models import AppSettings, BankQuestion, Interview, InterviewQuestion, InterviewTurn, JudgmentInterview, JudgmentQuestion
from app.services import answer_processing
from app.services.question_generation import GeneratedQuestion
from test_interviews import (
    CUSTOM_BODY, PREDEFINED_BODY, ROLE_ID, FakeQuestionGenerator,
    db_client, sqlite_session_factory,
)


@pytest.fixture
def flow(sqlite_session_factory, tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path))
    with sqlite_session_factory() as session:
        session.add_all([
            BankQuestion(id=uuid4(), role_id=ROLE_ID, position=i,
                         text=f"Question {i}", rubric=f"Rubric {i}")
            for i in (1, 2)
        ])
        session.commit()
    transcribe = Mock(return_value="  Candidate answer.  ")
    question_provider = Mock(return_value=ProviderResponse(
        content=json.dumps({"score": 2, "summary": "Meets the rubric."}), model="question-model",
    ))
    summary_provider = Mock(return_value=ProviderResponse(
        content=json.dumps({"summary": "Overall assessment."}), model="summary-model",
    ))
    monkeypatch.setattr(answer_processing.speech, "transcribe", transcribe)
    monkeypatch.setattr(evaluation_service, "request_question_judgment", question_provider)
    monkeypatch.setattr(evaluation_service, "request_interview_summary", summary_provider)
    monkeypatch.setattr("evaluation.follow_up.request_follow_up_question", Mock(
        return_value=ProviderResponse(content='{"follow_up_question": ""}', model="follow-up-model"),
    ))
    client = db_client(
        sqlite_session_factory,
        FakeQuestionGenerator([
            GeneratedQuestion(text=f"Custom Question {i}", rubric=f"Custom Rubric {i}")
            for i in (1, 2)
        ]),
    )
    response = client.post("/interviews", json=PREDEFINED_BODY)
    assert response.status_code == 201
    return SimpleNamespace(
        client=client, interview=response.json(), directory=tmp_path,
        sessions=sqlite_session_factory, transcribe=transcribe,
        question_provider=question_provider, summary_provider=summary_provider,
    )


def url(flow, index):
    question = flow.interview["questions"][index]
    return f"/interviews/{flow.interview['id']}/questions/{question['id']}/answer"


def form():
    return {"endedBy": "button", "clientTurnId": str(uuid4()), "answerType": "normal"}


FILES = {"audio": ("answer.webm", b"recording", "audio/webm")}


def results(flow):
    response = flow.client.get(f"/interviews/{flow.interview['id']}/results")
    assert response.status_code == 200
    return response.json()


def assert_stored(flow, answers, recordings=None):
    with flow.sessions() as session:
        assert session.scalar(select(func.count()).select_from(InterviewTurn)) == answers
        assert session.scalar(select(func.count()).select_from(JudgmentQuestion)) == answers
        assert session.scalar(select(JudgmentInterview)) is None
        interview = session.get(Interview, UUID(flow.interview["id"]))
        assert interview.status == "created"
        assert interview.ended_at is None
    assert len(list(flow.directory.iterdir())) == (answers if recordings is None else recordings)


@pytest.mark.parametrize(("scores", "expected"), [([2, 1], 75), ([0, 0], 0), ([2, 2], 100)])
def test_complete_bank_interview_and_query_results(flow, scores, expected):
    initial = results(flow)
    assert initial["source"] == "bank"
    assert initial["evaluation"] is None
    assert all(q["evaluation"] is None and q["answers"] == [] for q in initial["questions"])
    for index, score in enumerate(scores):
        flow.question_provider.return_value = ProviderResponse(
            content=json.dumps({"score": score, "summary": f"Assessment {index}."}),
            model="question-model",
        )
        data = form()
        response = flow.client.post(url(flow, index), data=data, files=FILES)
        assert response.status_code == 201
        assert set(response.json()) == {"turnId", "nextAction"}
        assert response.json()["nextAction"]["action"] == ("next-question" if index == 0 else "end")
        assert flow.client.post(url(flow, index), data=data, files=FILES).json() == response.json()
        assert flow.transcribe.call_count == flow.question_provider.call_count == index + 1
        assert flow.summary_provider.call_count == index
        current = results(flow)
        item = current["questions"][index]
        assert item["questionId"] == flow.interview["questions"][index]["id"]
        assert item["evaluation"].pop("summaryAudioUrl").startswith(f"/interviews/{flow.interview['id']}/audio/")
        assert item["evaluation"] == {
            "score": score, "summary": f"Assessment {index}.", "model": "question-model",
            "promptVersion": QUESTION_PROMPT_VERSION,
        }
        assert item["answers"] == [{
            "turnId": response.json()["turnId"], "answerType": "normal", "transcript": "Candidate answer.",
        }]
        with flow.sessions() as session:
            turn = session.get(InterviewTurn, UUID(response.json()["turnId"]))
            assert (flow.directory / turn.audio_url).read_bytes() == b"recording"
        if index == 0:
            assert current["status"] == "created"
            assert current["evaluation"] is None
            assert current["questions"][1]["answers"] == []
    assert current["status"] == "completed"
    assert current["endedAt"] is not None
    assert current["evaluation"].pop("summaryAudioUrl").startswith(f"/interviews/{flow.interview['id']}/audio/")
    assert current["evaluation"] == {
        "score": expected, "summary": "Overall assessment.", "model": "summary-model",
        "promptVersion": INTERVIEW_SUMMARY_PROMPT_VERSION,
    }
    with flow.sessions() as session:
        assert session.scalar(select(func.count()).select_from(JudgmentInterview)) == 1
        assert session.scalar(select(JudgmentInterview)).created_at is not None
    # Conflicting reuse of a submission key must not rerun inference.
    changed = {"audio": ("answer.webm", b"different audio", "audio/webm")}
    assert flow.client.post(url(flow, 1), data=data, files=changed).status_code == 409
    assert flow.transcribe.call_count == 2
    assert flow.summary_provider.call_count == 1


@pytest.mark.parametrize("silence", ["", "   "])
def test_silence_requires_a_new_recording(flow, silence):
    flow.transcribe.return_value = silence
    response = flow.client.post(url(flow, 0), data=form(), files=FILES)
    assert response.status_code == 422
    assert response.json() == {
        "detail": "No speech was detected. Record your answer again.",
        "errorCode": "NO_SPEECH_DETECTED", "retryable": False,
    }
    assert_stored(flow, 0)
    flow.question_provider.assert_not_called()
    flow.summary_provider.assert_not_called()
    flow.transcribe.return_value = "New answer."
    assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201


def test_completion_uses_the_interview_snapshot_after_bank_and_settings_changes(flow):
    assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201
    with flow.sessions() as session:
        session.get(AppSettings, 1).question_limit = 10
        session.add(BankQuestion(
            id=uuid4(), role_id=ROLE_ID, position=3, text="New bank question", rubric="New rubric",
        ))
        session.commit()
    response = flow.client.post(url(flow, 1), data=form(), files=FILES)
    assert response.status_code == 201
    assert response.json()["nextAction"]["action"] == "end"
    payload = results(flow)
    assert len(payload["questions"]) == 2
    assert payload["evaluation"]["score"] == 100


@pytest.mark.parametrize(("stage", "code"), [
    ("transcribe", "TRANSCRIPTION_FAILED"),
    ("question_provider", "QUESTION_EVALUATION_FAILED"),
    ("summary_provider", "INTERVIEW_EVALUATION_FAILED"),
])
def test_failed_processing_can_retry_without_partial_records(flow, stage, code):
    index = 1 if stage == "summary_provider" else 0
    if index:
        assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201
    data = form()
    provider = getattr(flow, stage)
    provider.side_effect = SpeechProviderError("Unavailable") if stage == "transcribe" else EvaluationProviderError("Unavailable")
    response = flow.client.post(url(flow, index), data=data, files=FILES)
    assert response.status_code == 503
    assert response.json()["errorCode"] == code
    assert response.json()["retryable"] is True
    assert_stored(flow, index, recordings=index + 1)
    assert results(flow)["evaluation"] is None
    provider.side_effect = None
    assert flow.client.post(url(flow, index), data=data, files=FILES).status_code == 201


@pytest.mark.parametrize("stage", ["question_provider", "summary_provider"])
def test_invalid_model_output_fails_after_corrective_retry(flow, stage):
    index = 1 if stage == "summary_provider" else 0
    if index:
        assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201
    provider = getattr(flow, stage)
    provider.return_value = ProviderResponse(content="not json", model="test-model")
    response = flow.client.post(url(flow, index), data=form(), files=FILES)
    assert response.status_code == 503
    assert response.json()["retryable"] is True
    assert provider.call_count == 2
    assert_stored(flow, index, recordings=index + 1)


def test_evaluation_metrics_keep_failed_attempts_and_aggregate_interview(flow, monkeypatch):
    monkeypatch.setenv("EVALUATION_TOKEN_PRICING_JSON", json.dumps({
        model: {"version": "test-v1", "inputUsdPerMillion": "1", "outputUsdPerMillion": "2"}
        for model in ("question-model", "summary-model")
    }))
    usage = {
        "requestedModel": "question-model", "prompt_eval_count": 100,
        "eval_count": 10, "eval_duration": 1_000_000,
    }
    invalid = ProviderResponse("not json", "question-model:latest", usage)
    valid = ProviderResponse(
        '{"score":2,"summary":"Valid."}', "question-model:latest", usage,
    )
    flow.question_provider.side_effect = [invalid, invalid, invalid, valid, valid]
    flow.summary_provider.return_value = ProviderResponse(
        '{"summary":"Complete."}', "summary-model:latest",
        {**usage, "requestedModel": "summary-model"},
    )
    metrics_url = f"/interviews/{flow.interview['id']}/metrics"
    assert flow.client.get(metrics_url).json()["answers"] == []
    submission = form()
    assert flow.client.post(url(flow, 0), data=submission, files=FILES).status_code == 503
    pending = flow.client.get(metrics_url).json()["answers"][0]
    assert pending["turnId"] is None
    failed = pending["evaluations"][0]
    assert failed["status"] == "validation_failed"
    detail_url = f"{metrics_url}/evaluations/{failed['evaluationId']}"
    detail = flow.client.get(detail_url).json()
    assert [row["validationFailure"]["terminal"] for row in detail["attempts"]] == [False, True]
    assert detail["attempts"][0]["provider"]["eval_duration"] == 1_000_000
    assert [item["role"] for item in detail["attempts"][0]["messages"]] == ["system", "user"]
    assert {item["field"] for item in detail["attempts"][0]["messages"][1]["components"]} == {
        "question", "rubric", "answers",
    }
    assert "Candidate answer." not in json.dumps(detail)

    accepted = flow.client.post(url(flow, 0), data=submission, files=FILES)
    assert accepted.status_code == 201
    assert flow.client.post(url(flow, 0), data=submission, files=FILES).json() == accepted.json()
    completed = flow.client.post(url(flow, 1), data=form(), files=FILES)
    assert completed.status_code == 201
    report = flow.client.get(metrics_url).json()
    assert report["answers"][0]["turnId"] == accepted.json()["turnId"]
    assert len(report["answers"][0]["evaluations"]) == 2
    assert len(report["interviewSummaryEvaluations"]) == 1
    totals = report["totals"]
    assert totals["attempts"] == 6
    assert totals["correctiveRetries"] == 2
    assert totals["modelValidationFailures"] == 3
    assert totals["terminalValidationFailures"] == 1
    assert totals["totalTokens"] == 660
    assert Decimal(totals["estimatedCostUsd"]) == Decimal("0.00072")
    assert totals["evaluationLatencyMs"] >= totals["providerLatencyMs"] >= 0
    summary_id = report["interviewSummaryEvaluations"][0]["evaluationId"]
    summary_detail = flow.client.get(f"{metrics_url}/evaluations/{summary_id}").json()
    assert summary_detail["contributingTurnIds"] == [
        accepted.json()["turnId"], completed.json()["turnId"],
    ]
    assert flow.client.get(
        f"/interviews/{uuid4()}/metrics/evaluations/{failed['evaluationId']}"
    ).status_code == 404


@pytest.mark.parametrize("rubric", [None, "", "   "])
def test_bank_question_without_rubric_cannot_advance(flow, rubric):
    with flow.sessions() as session:
        session.get(InterviewQuestion, UUID(flow.interview["questions"][0]["id"])).rubric = rubric
        session.commit()
    response = flow.client.post(url(flow, 0), data=form(), files=FILES)
    assert response.status_code == 409
    assert response.json()["errorCode"] == "QUESTION_RUBRIC_MISSING"
    assert_stored(flow, 0, recordings=1)
    flow.transcribe.assert_not_called()


@pytest.mark.parametrize("previous_state", ["missing", "duplicate", "invalid", "unanswered"])
def test_final_evaluation_requires_all_question_judgments(flow, previous_state):
    assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201
    with flow.sessions() as session:
        saved = session.scalar(select(JudgmentQuestion))
        if previous_state == "missing":
            session.delete(saved)
        elif previous_state == "duplicate":
            session.add(JudgmentQuestion(
                id=uuid4(), interview_question_id=saved.interview_question_id,
                score=saved.score, summary=saved.summary, model=saved.model,
                prompt_version=saved.prompt_version, created_at=saved.created_at,
            ))
        elif previous_state == "invalid":
            saved.summary = " "
        else:
            session.scalar(select(InterviewTurn)).transcript = None
        session.commit()
    response = flow.client.post(url(flow, 1), data=form(), files=FILES)
    assert response.status_code == 409
    assert response.json()["errorCode"] == "INTERVIEW_NOT_READY"
    assert flow.question_provider.call_count == 2
    flow.summary_provider.assert_not_called()
    metrics = flow.client.get(f"/interviews/{flow.interview['id']}/metrics").json()
    assert len(metrics["answers"]) == 2
    assert len(metrics["interviewSummaryEvaluations"]) == 1
    assert metrics["interviewSummaryEvaluations"][0]["status"] == "input_failed"
    assert metrics["totals"]["attempts"] == 2
    with flow.sessions() as session:
        assert session.scalar(select(func.count()).select_from(InterviewTurn)) == 1
        assert session.scalar(select(JudgmentInterview)) is None
        assert session.get(Interview, UUID(flow.interview["id"])).ended_at is None
    assert len(list(flow.directory.iterdir())) == 2


@pytest.mark.parametrize("committed", [False, True])
def test_last_answer_commit_failure_replays_atomically(flow, monkeypatch, committed):
    assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201
    commit = Session.commit

    def lose_connection(session):
        if committed:
            commit(session)
        raise ConnectionError("Commit acknowledgement lost")

    data = form()
    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", lose_connection)
        assert flow.client.post(url(flow, 1), data=data, files=FILES).status_code == 500
    if not committed:
        assert_stored(flow, 1, recordings=2)
    retry = flow.client.post(url(flow, 1), data=data, files=FILES)
    assert retry.status_code == 201
    assert retry.json()["nextAction"]["action"] == "end"
    assert flow.transcribe.call_count == (2 if committed else 3)
    assert flow.summary_provider.call_count == (1 if committed else 2)
    with flow.sessions() as session:
        assert session.scalar(select(func.count()).select_from(InterviewTurn)) == 2
        assert session.scalar(select(func.count()).select_from(JudgmentQuestion)) == 2
        assert session.scalar(select(func.count()).select_from(JudgmentInterview)) == 1
    assert len(list(flow.directory.iterdir())) == 2


def test_audio_write_failure_rolls_back_final_evaluation(flow, monkeypatch):
    from app.routers import answers

    assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201

    def fail_write(source, destination):
        destination.write(b"partial")
        raise OSError("Storage unavailable")

    data = form()
    with monkeypatch.context() as patch:
        patch.setattr(answers, "copyfileobj", fail_write)
        assert flow.client.post(url(flow, 1), data=data, files=FILES).status_code == 500
    assert_stored(flow, 1)
    assert flow.client.post(url(flow, 1), data=data, files=FILES).status_code == 201


def test_unknown_and_out_of_order_questions_do_not_invoke_modules(flow):
    assert flow.client.post(url(flow, 1), data=form(), files=FILES).status_code == 409
    response = flow.client.post(
        f"/interviews/{uuid4()}/questions/{uuid4()}/answer", data=form(), files=FILES,
    )
    assert response.status_code == 404
    missing = flow.client.get(f"/interviews/{uuid4()}/results")
    assert missing.status_code == 404
    assert missing.json()["errorCode"] == "INTERVIEW_NOT_FOUND"
    assert flow.client.get("/interviews/not-a-uuid/results").status_code == 422
    flow.transcribe.assert_not_called()
    flow.question_provider.assert_not_called()
    flow.summary_provider.assert_not_called()


def test_custom_interviews_are_transcribed_and_evaluated(flow):
    custom = flow.client.post("/interviews", json=CUSTOM_BODY).json()
    for index, question in enumerate(custom["questions"]):
        response = flow.client.post(
            f"/interviews/{custom['id']}/questions/{question['id']}/answer", data=form(), files=FILES,
        )
        assert response.status_code == 201
        expected_action = "next-question" if index == 0 else "end"
        assert response.json()["nextAction"]["action"] == expected_action

    payload = flow.client.get(f"/interviews/{custom['id']}/results").json()
    assert payload["source"] == "generated"
    assert payload["status"] == "completed"
    assert payload["evaluation"]["score"] == 100
    assert payload["evaluation"]["summary"] == "Overall assessment."
    assert payload["evaluation"]["model"] == "summary-model"
    assert payload["evaluation"]["promptVersion"] == INTERVIEW_SUMMARY_PROMPT_VERSION
    assert payload["evaluation"]["summaryAudioUrl"].startswith(
        f"/interviews/{custom['id']}/audio/interview-summaries/"
    )
    assert len(payload["questions"]) == 2
    for question in payload["questions"]:
        assert question["answers"][0]["transcript"] == "Candidate answer."
        assert question["evaluation"]["score"] == 2
        assert question["evaluation"]["summary"] == "Meets the rubric."
        assert question["evaluation"]["model"] == "question-model"
        assert question["evaluation"]["promptVersion"] == QUESTION_PROMPT_VERSION
        assert question["evaluation"]["summaryAudioUrl"].startswith(
            f"/interviews/{custom['id']}/audio/question-summaries/"
        )
    assert flow.transcribe.call_count == 2
    assert flow.question_provider.call_count == 2
    assert flow.summary_provider.call_count == 1


def test_custom_interview_question_without_rubric_returns_409(flow):
    custom = flow.client.post("/interviews", json=CUSTOM_BODY).json()
    first_id = custom["questions"][0]["id"]
    with flow.sessions() as session:
        session.get(InterviewQuestion, UUID(first_id)).rubric = None
        session.commit()

    response = flow.client.post(
        f"/interviews/{custom['id']}/questions/{first_id}/answer", data=form(), files=FILES,
    )
    assert response.status_code == 409
    assert response.json()["errorCode"] == "QUESTION_RUBRIC_MISSING"
    assert response.json()["retryable"] is False
    flow.transcribe.assert_not_called()
    flow.question_provider.assert_not_called()


def test_in_flight_audio_only_custom_interview_completes_without_evaluation(flow):
    """A custom interview with Q1 answered pre-deploy (audio-only) finishes cleanly."""
    custom = flow.client.post("/interviews", json=CUSTOM_BODY).json()
    first_id = UUID(custom["questions"][0]["id"])
    second_id = custom["questions"][1]["id"]
    with flow.sessions() as session:
        # Simulate Q1 stored under the old audio-only flow while evaluation_enabled=True.
        session.add(
            InterviewTurn(
                id=uuid4(),
                interview_question_id=first_id,
                sequence=1,
                speaker="candidate",
                kind="answer",
                client_turn_id=uuid4(),
                ended_by="button",
                transcript=None,
                audio_url="pre-deploy-q1.webm",
                next_action="next-question",
                next_question=custom["questions"][1]["text"],
            )
        )
        session.commit()

    response = flow.client.post(
        f"/interviews/{custom['id']}/questions/{second_id}/answer",
        data=form(),
        files=FILES,
    )
    assert response.status_code == 201
    assert response.json()["nextAction"] == {
        "action": "end",
        "question": None,
        "audioUrl": None,
    }
    payload = flow.client.get(f"/interviews/{custom['id']}/results").json()
    assert payload["source"] == "generated"
    assert payload["status"] == "completed"
    assert payload["evaluation"] is None
    assert all(q["evaluation"] is None for q in payload["questions"])
    flow.transcribe.assert_not_called()
    flow.question_provider.assert_not_called()
    flow.summary_provider.assert_not_called()


def test_results_contract_is_in_openapi(flow):
    schema = flow.client.app.openapi()
    operation = schema["paths"]["/interviews/{interviewId}/results"]["get"]
    assert operation["operationId"] == "getInterviewResults"
    assert set(operation["responses"]) == {"200", "404", "422", "500"}
    final = schema["components"]["schemas"]["InterviewEvaluationResult"]["properties"]["score"]
    assert final["minimum"] == 0
    assert final["maximum"] == 100


def test_existing_bank_interview_can_finish_without_historical_judgments(flow):
    with flow.sessions() as session:
        session.get(Interview, UUID(flow.interview["id"])).evaluation_enabled = False
        session.commit()
    for index in range(2):
        assert flow.client.post(url(flow, index), data=form(), files=FILES).status_code == 201
    assert results(flow)["status"] == "completed"
    assert results(flow)["evaluation"] is None
    flow.transcribe.assert_not_called()


def test_models_run_without_an_open_database_transaction(flow):
    from app.db import get_db
    active = []
    def database():
        with flow.sessions() as session:
            active.append(session)
            yield session
    flow.client.app.dependency_overrides[get_db] = database
    def check(provider):
        result = provider.return_value
        def infer(*args):
            assert not active[-1].in_transaction()
            assert any(p.read_bytes() == b"recording" for p in flow.directory.iterdir())
            return result
        provider.side_effect = infer
    for provider in (flow.transcribe, flow.question_provider, flow.summary_provider):
        check(provider)
    for index in range(2):
        assert flow.client.post(url(flow, index), data=form(), files=FILES).status_code == 201


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("same_key", [True, False])
def test_revalidates_after_another_submission_finishes_during_inference(flow, same_key, index):
    if index:
        assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201
    completed = {}
    data = form()
    other = data if same_key else form()
    def concurrent_answer(audio):
        flow.transcribe.side_effect = None
        response = flow.client.post(url(flow, index), data=other, files=FILES)
        assert response.status_code == 201
        completed.update(response.json())
        return "Candidate answer."
    flow.transcribe.side_effect = concurrent_answer
    response = flow.client.post(url(flow, index), data=data, files=FILES)
    assert response.status_code == (201 if same_key else 409)
    if same_key:
        assert response.json() == completed
    with flow.sessions() as session:
        assert session.scalar(select(func.count()).select_from(InterviewTurn)) == index + 1
        assert session.scalar(select(func.count()).select_from(JudgmentQuestion)) == index + 1


@pytest.mark.parametrize("silent_finishes_first", [True, False])
def test_silence_cleanup_preserves_concurrent_success(flow, silent_finishes_first):
    data = form()

    def overlapping_transcription(audio):
        flow.transcribe.side_effect = None
        flow.transcribe.return_value = "" if silent_finishes_first else "Candidate answer."
        other = flow.client.post(url(flow, 0), data=data, files=FILES)
        assert other.status_code == (422 if silent_finishes_first else 201)
        return "Candidate answer." if silent_finishes_first else ""

    flow.transcribe.side_effect = overlapping_transcription
    response = flow.client.post(url(flow, 0), data=data, files=FILES)
    assert response.status_code == 201
    with flow.sessions() as session:
        turn = session.get(InterviewTurn, UUID(response.json()["turnId"]))
        assert (flow.directory / turn.audio_url).read_bytes() == b"recording"
    assert_stored(flow, 1)


def test_play_question_audio(flow, monkeypatch):
    monkeypatch.setenv("INTERVIEWER_AUDIO_DIR", str(flow.directory / "voice"))
    synth = Mock(side_effect=[SpeechProviderError("Unavailable"), b"cached wav"])
    monkeypatch.setattr(answer_processing.speech, "synthesize", synth)
    question = flow.interview["questions"][0]
    url = question["audioUrl"]
    assert flow.client.get(url.replace(flow.interview["id"], str(uuid4()))).status_code == 404
    assert flow.client.get(url).status_code == 503
    for _ in range(2):
        response = flow.client.get(url)
        assert response.headers["content-type"] == "audio/wav"
        assert response.content == b"cached wav"
    assert synth.call_count == 2
    synth.assert_called_with(question["text"])

def test_partial_answer_triggers_follow_up_then_scores_both_answers(flow, monkeypatch):
    question = "What did you measure?"
    provider = Mock(return_value=ProviderResponse(
        content=json.dumps({"follow_up_question": question}), model="follow-up-model",
    ))
    monkeypatch.setattr("evaluation.follow_up.request_follow_up_question", provider)
    flow.question_provider.return_value = ProviderResponse(
        content='{"score": 1, "summary": "Partial evidence."}', model="question-model",
    )
    data = form()
    response = flow.client.post(url(flow, 0), data=data, files=FILES)
    assert response.status_code == 201
    assert response.json()["nextAction"]["question"] == question
    assert response.json()["nextAction"]["action"] == "followup"
    assert flow.client.post(url(flow, 0), data=data, files=FILES).json() == response.json()
    assert results(flow)["questions"][0]["evaluation"] is None
    flow.transcribe.return_value = "I measured latency."
    flow.question_provider.return_value = ProviderResponse(
        content='{"score": 2, "summary": "Complete evidence."}', model="question-model",
    )
    response = flow.client.post(url(flow, 0), data={**form(), "answerType": "follow_up_answer"}, files=FILES)
    assert response.json()["nextAction"]["action"] == "next-question"
    item = results(flow)["questions"][0]
    assert item["evaluation"]["score"] == 2
    assert [a["transcript"] for a in item["answers"]] == ["Candidate answer.", "I measured latency."]
    provider.assert_called_once()
    assert flow.question_provider.call_count == 2


def test_follow_up_provider_failure_is_measured_and_retryable(flow, monkeypatch):
    flow.question_provider.return_value = ProviderResponse(
        content='{"score": 1, "summary": "Partial evidence."}', model="question-model",
    )
    provider = Mock(side_effect=EvaluationProviderError("Unavailable"))
    monkeypatch.setattr("evaluation.follow_up.request_follow_up_question", provider)
    data = form()
    response = flow.client.post(url(flow, 0), data=data, files=FILES)
    assert response.status_code == 503
    assert response.json()["errorCode"] == "FOLLOW_UP_GENERATION_FAILED"
    metrics = flow.client.get(f"/interviews/{flow.interview['id']}/metrics").json()
    run, = metrics["answers"][0]["evaluations"]
    assert run["status"] == "provider_failed"
    assert run["totals"]["attempts"] == 2
    assert run["turnId"] is None
    provider.side_effect = None
    provider.return_value = ProviderResponse(content='{"follow_up_question": ""}', model="follow-up-model")
    retry = flow.client.post(url(flow, 0), data=data, files=FILES)
    assert retry.status_code == 201
    assert retry.json()["nextAction"]["action"] == "next-question"


def test_missing_prior_judgment_allows_last_question_follow_up(flow, monkeypatch):
    assert flow.client.post(url(flow, 0), data=form(), files=FILES).status_code == 201
    with flow.sessions() as session:
        session.delete(session.scalar(select(JudgmentQuestion)))
        session.commit()
    flow.question_provider.return_value = ProviderResponse(
        content='{"score": 1, "summary": "Partial answer."}', model="question-model",
    )
    monkeypatch.setattr("evaluation.follow_up.request_follow_up_question", Mock(
        return_value=ProviderResponse(content='{"follow_up_question": "Which metric?"}', model="model"),
    ))
    response = flow.client.post(url(flow, 1), data=form(), files=FILES)
    assert response.status_code == 201
    assert response.json()["nextAction"]["action"] == "followup"
    flow.summary_provider.assert_not_called()
