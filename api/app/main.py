import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.errors import UnhandledErrorMiddleware, register_exception_handlers
from app.audio import audio_directory
from app.routers import interviewer_audio, answers, interviews, metrics, results, roles, settings

OPENAPI_PATH = Path(__file__).resolve().parents[1] / "openapi.json"


class HealthResponse(BaseModel):
    status: str


def cors_origins() -> list[str]:
    configured = os.environ.get("CORS_ORIGINS", "http://localhost:5173")
    return [origin.strip() for origin in configured.split(",") if origin.strip()]


def write_openapi(application: FastAPI) -> None:
    OPENAPI_PATH.write_text(
        json.dumps(application.openapi(), indent=2) + "\n", encoding="utf-8"
    )


@asynccontextmanager
async def lifespan(application: FastAPI):
    audio_directory().mkdir(parents=True, exist_ok=True)
    write_openapi(application)
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title="AI Interviewer API", version="0.1.0", lifespan=lifespan
    )
    application.add_middleware(UnhandledErrorMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(roles.router)
    application.include_router(interviews.router)
    application.include_router(interviewer_audio.router)
    application.include_router(answers.router)
    application.include_router(results.router)
    application.include_router(settings.router)
    application.include_router(metrics.router)
    register_exception_handlers(application)

    @application.get(
        "/health",
        response_model=HealthResponse,
        tags=["health"],
        operation_id="getHealth",
    )
    def get_health() -> HealthResponse:
        return HealthResponse(status="ok")

    return application


app = create_app()
