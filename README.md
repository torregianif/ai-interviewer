# AI Interviewer

Voice interview proof of concept. The React app and the FastAPI app run in Docker. Speech, evaluation, and question generation are Python packages imported by the API.

## Owners

- `ui` — frontend
- `api` — backend
- `db` — Prisma schema, migrations, and seed
- `modules/speech` — speech to text and speech synthesis
- `modules/evaluation` — question scores, interview score, and accuracy
- `modules/local_llm` — shared local Ollama transport and structured output
- `modules/questions` — custom-role questions and acknowledgements

## Run

```bash
docker compose up --build
```

- Web: http://localhost:5173
- API: http://localhost:8000/health
- API docs: http://localhost:8000/docs

Compose applies `db/prisma/migrations` and runs the seed before the API starts. The seed inserts the default interview limits and can run again without duplicating that row.

See [OpenAPI and Orval](#openapi-and-orval) for how a backend change becomes a frontend hook.

## Ollama Setup

AI Interviewer uses Ollama with `qwen2.5:3b` for local LLM evaluation. The
standard Compose startup includes Ollama and installs the configured model; no
host Ollama installation or manual model pull is required.

```bash
docker compose up --build
```

On the first run, `ollama-init` downloads the model before the API starts. The
download can take several minutes. Later runs reuse the model from the
persistent `ollama_data` volume. The API communicates with Ollama at
`http://ollama:11434` on the Compose network. To inspect the installed models:

```bash
docker compose exec ollama ollama list
```

On macOS, containerized Ollama may be slower than the native installation due to differences in hardware acceleration.

### Optional demo mode with native Ollama

Use Docker Compose 2.24.4 or newer. Start [Ollama](https://ollama.com/download)
on the host and check `ollama list`. If needed, run `ollama pull qwen2.5:3b`
once on the host. The Docker model volume is separate. If you set
`EVALUATION_MODEL`, install that model instead.

From the repository root, start the usual app with the native overlay.

```bash
docker compose -f docker-compose.yml -f docker-compose.native.yml up --build
```

Wait for `Warm-up complete` and Vite to start, then open http://localhost:5173.
The API runs one synthetic question through the real scoring prompt before
serving traffic. It checks the model is in memory and discards the result.
This creates no interview, recordings or stored metrics. The UI, migrations,
volumes and scoring rules stay the same. Switch modes between interviews.

- Docker Desktop uses `host.docker.internal:11434`. On Linux Engine, set
  `NATIVE_OLLAMA_HOST` to a private host address that Ollama listens on and
  Docker can reach on port 11434. Keep the service off public interfaces.
- This mode skips the Docker model pull and uses the host even if the old
  Ollama container is still running. If warm-up fails, check the API logs
  and host Ollama, then rerun the startup command.
- In native mode each chat request asks Ollama to keep the model in memory
  for 60 minutes. Set `NATIVE_OLLAMA_KEEP_ALIVE_MINUTES` to a positive whole
  number before starting Compose to change this. Check `ollama ps` on the
  host after warm-up. The model uses memory while idle. Prompt cache reuse
  is not guaranteed. The standard Compose configuration keeps Ollama's defaults.
- Warm-up runs once per API container start. If the app is already running
  or has been idle, refresh it just before the demo from another terminal.

```bash
docker compose exec -T api python -m app.warmup
```

To compare modes, run the refresh above followed by this probe in each
mode. It scores a second synthetic question. Keep the model and settings fixed.

```bash
docker compose exec -T api python -m app.warmup --probe
```

Compare the printed endpoint, P1 scoring time, attempts, cached prompt tokens
and output length. Missing counters show as `n/a`. For end-to-end latency,
use the same predefined role and answers and time **Done** to the next
question separately from follow-ups and final results. Speech, custom
question generation and summaries have their own latency.

To return to Docker Ollama, stop the foreground stack with Ctrl+C and run
`docker compose up --build`. Keep the volumes.

### Configuration

The evaluation model and endpoint can be configured through:

- `EVALUATION_BASE_URL`
- `EVALUATION_MODEL`
- `EVALUATION_TOKEN_PRICING_JSON`

The default evaluation model is `qwen2.5:3b`.

Model overrides use the same Evaluation module, prompts, and scoring contracts.

Compose forwards `EVALUATION_TOKEN_PRICING_JSON` to the API. The default is illustrative USD rates per million tokens for `qwen2.5:3b`:

```json
{"qwen2.5:3b":{"version":"internal-v1","inputUsdPerMillion":"0.10","outputUsdPerMillion":"0.30"}}
```

Override that variable to use other rates. Cost is stored when each evaluation attempt is saved. Interviews recorded before pricing was available keep a null cost. Recreate the API after changing the rates, then run a new interview.

## OpenAPI and Orval

FastAPI is the source of the contract. Each route and each Pydantic response model is described by the app, and FastAPI turns that into an OpenAPI document.

On startup, and again after every reload, the API writes that document to `api/openapi.json`. Uvicorn runs with `--reload`, so saving a route or a response model restarts the process and rewrites the file. Interactive docs stay available at http://localhost:8000/docs.

Compose mounts `api/openapi.json` into the web container. The web `dev` script waits for that file, then runs Orval in watch mode next to Vite. When the file changes, Orval regenerates the client in `ui/src/api/generated`.

Orval is configured in `ui/orval.config.ts`:

- Input is `../api/openapi.json`.
- Output is grouped by OpenAPI tag, one folder per tag.
- Each endpoint becomes an Axios call and a TanStack Query hook.
- Those calls go through `ui/src/api/mutator/custom-instance.ts`, which sends them to `VITE_API_URL` (http://localhost:8000 in Compose).

A `GET /health` route tagged `health` with `operation_id="getHealth"` produces `useGetHealth` in `ui/src/api/generated/health/health.ts`. Import that hook. Do not edit the generated files. The next backend reload replaces them.

To regenerate once without the watcher, from `ui`:

```bash
npm run generate
```

## Audio

Recordings are files on the `audio_data` Docker volume, mounted at `/data/audio` in the API container. PostgreSQL stores the path. The files are not in git.

The interview UI plays the interviewer WAV from `audioUrl` and lip-syncs a 3D TalkingHead avatar. The sample avatar `ui/public/avatars/avatarsdk.glb` is an AvatarSDK model used for this non-commercial demo.

On a host such as Railway, attach a persistent volume to the API service at `/data/audio`. The Compose volume is only for local Docker.

## Backend interview flow

Interviews using predefined roles now connect audio upload, Whisper transcription, question evaluation, and final interview evaluation. Each question receives a score from 0 to 2. The final score ranges from 0 to 100 and includes an overall summary. The API saves the actual model and prompt version for both evaluations.

Processing is synchronous. An answer advances the interview only after its recording, transcript, and evaluation are saved. The final answer also saves the overall evaluation before marking the interview completed. Confirmed submissions can be replayed with the same `clientTurnId` without repeating inference.

`GET /interviews/{interviewId}/results` returns the interview status, ordered questions, candidate transcripts, question evaluations, and final evaluation. Unanswered questions have empty `answers` and a null `evaluation`; the overall `evaluation` stays null until completion. Question and interview evaluations include `score`, `summary`, `model`, and `promptVersion`.

The complete evaluated flow covers both predefined roles and custom roles (whose generated questions include rubrics). Interviews created before the evaluation-mode migration keep their audio-only behavior. Automatic follow-ups are not integrated yet.

See [Run the backend interview flow](api/README.md) for Ollama setup, API requests, and retry behavior.

## Interview list and detail

`GET /interviews` returns `{ "items": [...] }` with `candidateName`, `roleName`, `interviewDate` (`startedAt`), `status`, and the latest interview `evaluation` score, or `null` if the interview is not judged yet. Newest interviews come first.

`GET /interviews/{interviewId}` returns the candidate, role, date, status, latest interview judgment, and each question with its turns and latest question judgment. Unknown interviews return `404`.

## Metrics

`GET /metrics` returns latency, cost, and the latest accuracy run. Accuracy is the evaluation module's agreement with its labeled answer set. The stub reports 12 of 15.

The reviewer dashboard at `/metrics` shows that accuracy run plus live evaluation latency, tokens, cost, and reliability from `GET /interviews/{interviewId}/metrics`. Estimated cost uses `EVALUATION_TOKEN_PRICING_JSON` and appears on evaluations recorded after those rates are available.

## Module tests

```bash
docker build -f modules/speech/Dockerfile modules/speech
docker build -f modules/evaluation/Dockerfile .
docker build -f modules/questions/Dockerfile .
```

Each image runs pytest and then exits.

### Repeatable test workflow

To run an image's test command directly and always see the pytest output, build
the image with a tag and then run it as a disposable container:

```bash
docker build -t speech-tests -f modules/speech/Dockerfile modules/speech
docker run --rm speech-tests

docker build -t evaluation-tests -f modules/evaluation/Dockerfile .
docker run --rm evaluation-tests

docker build -t questions-tests -f modules/questions/Dockerfile .
docker run --rm questions-tests
```

Rebuild the image after changing its source, then rerun the corresponding
`docker run --rm` command.
