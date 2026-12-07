from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.errors import APIError, ErrorResponse
from app.repositories.settings import SettingsRepository, get_settings_repository

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingsResponse(BaseModel):
    questionLimit: int
    answerTimeSeconds: int
    maxFollowUps: int


@router.get(
    "",
    response_model=SettingsResponse,
    operation_id="getSettings",
    responses={500: {"model": ErrorResponse}},
)
def get_settings(
    repository: SettingsRepository = Depends(get_settings_repository),
) -> SettingsResponse:
    settings = repository.get_settings()
    if settings is None:
        # The seed in db/ always creates this row, so a missing row means the
        # database was not seeded. Retrying will not fix it.
        raise APIError(
            status_code=500,
            detail="Interview settings are not configured.",
            error_code="SETTINGS_NOT_CONFIGURED",
            retryable=False,
        )
    return SettingsResponse(
        questionLimit=settings.question_limit,
        answerTimeSeconds=settings.answer_time_seconds,
        maxFollowUps=settings.max_follow_ups,
    )
