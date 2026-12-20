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

AI Interviewer uses Ollama with `qwen2.5:3b` for local LLM evaluation.

Two setup options are supported. Choose one based on your development environment.

### Option A: Ollama on the host (default)

Install Ollama on your computer and download the model:

```bash
ollama pull qwen2.5:3b
```

Verify that Ollama is running:

```bash
curl http://localhost:11434/api/version
```

Start the application:

```bash
docker compose up --build
```

By default, the API connects to Ollama through:

`http://host.docker.internal:11434`

No additional configuration is required.

### Option B: Ollama in Docker (optional)

This option does not require installing Ollama on the host.

Start the Ollama container:

```bash
docker compose --profile ollama up -d ollama
```

Download the evaluation model into the container:

```bash
docker compose exec ollama ollama pull qwen2.5:3b
```

Start the application using the Docker Ollama endpoint:

```bash
EVALUATION_BASE_URL=http://ollama:11434 \
docker compose --profile ollama up --build -d
```

The API communicates with Ollama through the internal Docker network.

Models are stored in the persistent `ollama_data` volume, so they do not need to be downloaded on every startup.

On macOS, containerized Ollama may be slower than the native installation due to differences in hardware acceleration.

### Configuration

The `ollama` Docker Compose profile is optional and disabled by default.

The evaluation model and endpoint can be configured through:

- `EVALUATION_BASE_URL`
- `EVALUATION_MODEL`

The default evaluation model is `qwen2.5:3b`.

Both options use the same Evaluation module, prompts, and scoring contracts.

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

On a host such as Railway, attach a persistent volume to the API service at `/data/audio`. The Compose volume is only for local Docker.

## Backend interview flow

Interviews using predefined roles now connect audio upload, Whisper transcription, question evaluation, and final interview evaluation. Each question receives a score from 0 to 2. The final score ranges from 0 to 100 and includes an overall summary. The API saves the actual model and prompt version for both evaluations.

Processing is synchronous. An answer advances the interview only after its recording, transcript, and evaluation are saved. The final answer also saves the overall evaluation before marking the interview completed. Confirmed submissions can be replayed with the same `clientTurnId` without repeating inference.

`GET /interviews/{interviewId}/results` returns the interview status, ordered questions, candidate transcripts, question evaluations, and final evaluation. Unanswered questions have empty `answers` and a null `evaluation`; the overall `evaluation` stays null until completion. Question and interview evaluations include `score`, `summary`, `model`, and `promptVersion`.

The complete evaluated flow currently covers predefined roles only. Custom roles keep their placeholder questions and audio-only submission behavior; their evaluations remain null. Automatic follow-ups and speech synthesis are not integrated.

See [Run the backend interview flow](api/README.md) for Ollama setup, API requests, and retry behavior.

## Interview list and detail

`GET /interviews` returns `{ "items": [...] }` with `candidateName`, `roleName`, `interviewDate` (`startedAt`), `status`, and the latest interview `evaluation` score, or `null` if the interview is not judged yet. Newest interviews come first.

`GET /interviews/{interviewId}` returns the candidate, role, date, status, latest interview judgment, and each question with its turns and latest question judgment. Unknown interviews return `404`.

## Metrics

`GET /metrics` returns latency, cost, and the latest accuracy run. Accuracy is the evaluation module's agreement with its labeled answer set. The stub reports 12 of 15.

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
