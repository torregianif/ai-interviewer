# Local LLM Module

`local_llm` is the shared structured-output transport used by answer evaluation
and custom-role question generation. It sends provider-independent chat messages
and a caller-supplied JSON schema to Ollama's `/api/chat` endpoint, then returns
the response content and actual model identifier.

The service owns model, endpoint, inference, transport, and provider-response
validation. Domain modules remain responsible for their prompts, output parsing,
corrective retries, and public exception types.

## Shared configuration

| Variable | Default |
|---|---|
| `EVALUATION_MODEL` | `qwen2.5:3b` |
| `EVALUATION_BASE_URL` | `http://localhost:11434` |
| `EVALUATION_TEMPERATURE` | `0.0` |
| `EVALUATION_NUM_CTX` | `4096` |
| `EVALUATION_NUM_PREDICT` | `512` |

The established `EVALUATION_*` names are retained for compatibility, but these
settings now configure the shared model used by both domains. Callers may supply
a task-specific output limit; question generation uses
`QUESTIONS_NUM_PREDICT=2048` by default.
