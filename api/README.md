# Run the backend interview flow

Use a predefined role to test audio upload, transcription, question evaluation, final scoring, and result retrieval. The requests below exercise the backend directly, without the frontend.

## Start the services

Ollama can run either on the host machine or as an optional Docker
Compose service. Both configurations use the same evaluation model.

For setup instructions, see [Ollama Setup](../README.md#ollama-setup).

The commands below use the default host-based Ollama configuration.

Install Ollama on the host and start it so the API container can reach it. If Ollama is already running, configure that service to accept connections from the container instead of starting a second instance.

```bash
OLLAMA_HOST=0.0.0.0:11434 ollama serve
```

In a second terminal, download the model and start the application from the repository root:

```bash
ollama pull qwen2.5:3b
docker compose up --build
```

Compose applies the existing migrations and seeds the question bank. It connects the API to Ollama at `http://host.docker.internal:11434`. Override `EVALUATION_BASE_URL` and `EVALUATION_MODEL` if the service or model differs. The API also receives `EVALUATION_TEMPERATURE`, `EVALUATION_NUM_CTX`, and `EVALUATION_NUM_PREDICT`.

Whisper runs on CPU using the `base` model by default. The first answer downloads its model; the `speech_models` Docker volume preserves that cache. Set `SPEECH_WHISPER_MODEL` to choose another model. Export `SPEECH_LANGUAGE=es` or `SPEECH_LANGUAGE=en` before starting Compose to select a language, or leave it unset for automatic detection.

## Interview list and detail

```bash
curl http://localhost:8000/interviews
curl http://localhost:8000/interviews/INTERVIEW_ID
```

`GET /interviews` lists each interview with `candidateName`, `roleName`, `interviewDate`, `status`, and the latest `evaluation` score (`null` until judged). `GET /interviews/{interviewId}` returns the candidate, questions, turns, and latest judgments.

## Create and answer an interview

Interactive API documentation is available at `http://localhost:8000/docs`. The same flow can be exercised with curl:

```bash
curl http://localhost:8000/roles

curl -X POST http://localhost:8000/interviews \
  -H 'Content-Type: application/json' \
  -d '{"firstName":"Ada","lastName":"Lovelace","email":"ada@example.com","roleId":"2d1f6a58-5c8e-4f2b-8d4e-7a2b1c3d4e5f"}'
```

The sample uses the seeded Backend Developer role. Keep the returned interview `id` and `questions`. Answer each question in its returned order using an actual spoken recording. Replace `INTERVIEW_ID`, `QUESTION_ID`, and the recording path below.

```bash
curl -X POST http://localhost:8000/interviews/INTERVIEW_ID/questions/QUESTION_ID/answer \
  -F 'audio=@/path/to/answer.webm;type=audio/webm' \
  -F 'endedBy=button' \
  -F "clientTurnId=$(uuidgen)" \
  -F 'answerType=normal'
```

The response contains `turnId` and `nextAction`. A successful answer returns `next-question` until the last question returns `end`. The final request also computes and stores the final score and summary, so wait for the response before submitting again. For retry testing, keep the original `clientTurnId` rather than generating another UUID.

```bash
curl http://localhost:8000/interviews/INTERVIEW_ID/results
```

Results are available during the interview. Each item in `questions` includes `questionId`, `position`, `text`, `answers`, and `evaluation`. Each answer includes `turnId`, `answerType`, and `transcript`. The top-level `evaluation` contains the final score and summary after completion. The response also includes `interviewId`, `source`, `status`, and `endedAt`.

## Errors and retries

- `503 TRANSCRIPTION_FAILED`, `QUESTION_EVALUATION_FAILED`, or `INTERVIEW_EVALUATION_FAILED`: retry the same recording and form fields with the same `clientTurnId`. A failed final summary leaves the last answer pending and does not discard earlier answers.
- `422 NO_SPEECH_DETECTED`: record another answer for the same question and submit it with a new `clientTurnId`. Resending silence will not help. The frontend must offer a new recording for this error.
- `409 QUESTION_RUBRIC_MISSING`: the interview question needs a rubric before it can be evaluated. No score is invented and the answer does not advance.
- `409 INTERVIEW_NOT_READY`: a required earlier answer or evaluation is missing, invalid, or duplicated. Resolve the stored interview data before retrying; the API does not score an incomplete interview.
- A confirmed duplicate submission returns its stored response. Reusing its `clientTurnId` with different audio or form fields returns `409 TURN_CONFLICT`.

Errors use `{ "detail": "...", "errorCode": "...", "retryable": true }`, with `retryable` set according to the failure. Provider failures never become a candidate score of zero. Zero is a valid evaluation outcome.

## Completion policy

The required question set is the snapshot stored when the interview was created, not the current question bank or configured question limit. Each prior question must end with a candidate answer containing a transcript and have exactly one valid judgment. The current answer supplies its judgment within the same transaction. Missing or duplicate judgments prevent final evaluation.

Final scoring follows the evaluation module's existing equal-weight policy. The backend saves all judgments, including model and prompt metadata, and marks completion only after the summary succeeds. The audio is saved atomically before inference and retained on model or database failure. Turn and judgment writes remain transactional. A retry after a lost commit acknowledgement preserves the confirmed recording and stored response.

Custom-role generation, automatic follow-ups, and speech synthesis remain outside this flow. Interviews created before the evaluation-mode migration finish with the original audio-only behavior. Their evaluations remain null. Create a new bank interview to test scoring.

## Evaluation metrics

- `GET /interviews/{interviewId}/metrics` returns interview totals, answer groups, and separate final-summary evaluations. Interview totals include both question and final-summary evaluations. Evaluation latency sums the duration of each evaluation, including retries, and excludes transcription and upload time.
- `GET /interviews/{interviewId}/metrics/evaluations/{evaluationId}` returns the evaluation's ordered attempts, per-message and user-field token estimates, configuration, provider counters and timings, and validation outcomes. It works for failed submissions that never created an answer turn.

Question evaluation runs once the question closes. If there are follow-up answers, the same evaluation covers their combined transcripts and the drill-down identifies the contributing turns. An idempotent replay adds no metrics. A resubmission that reruns inference adds a new evaluation under the same answer group.

Ollama supplies the prompt and generated-token totals. Component sizes use an approximate UTF-8 byte-based count. The signed difference from Ollama's prompt count also reflects estimation error and cannot isolate template overhead. Schema hashes, inference settings, and token counts are collected without retaining prompt or completion text. Full token and cost totals are null if incomplete. The observed subtotals and coverage counters indicate what was measured.

Optional local chargeback rates are set on the API process through `EVALUATION_TOKEN_PRICING_JSON`, keyed by model. For example, `{"qwen2.5:3b":{"version":"internal-v1","inputUsdPerMillion":"0.10","outputUsdPerMillion":"0.30"}}` sets illustrative USD rates per million tokens. Without a rate, estimated cost is null. Metrics begin after the migration and instrumentation are deployed.

Whisper, follow-up generation, and Ollama run after the database read transaction is released. Before saving, the backend locks the interview again and verifies both the submission key and the full interview inputs. Concurrent identical requests can repeat inference, but persist a single response. A competing answer that changes the interview causes the stale submission to return a conflict.

Recordings rejected for silence are discarded. Recordings from temporary processing failures remain in the audio volume under an interview ID, client turn ID, and content digest. Repeating the same upload reuses that file. The current retry API still accepts the original audio upload. These retained files do not automatically resume processing after a browser reload.
