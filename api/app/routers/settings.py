from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.errors import APIError, ErrorResponse
from app.repositories.settings import (
    SettingsRecord,
    SettingsRepository,
    SettingsUpdate,
    get_settings_repository,
)

router = APIRouter(prefix="/settings", tags=["settings"])

# Accepted ranges for PATCH /settings. Predefined interviews copy at most this
# many bank questions. Custom interviews always generate 3 questions.
QUESTION_LIMIT_MIN, QUESTION_LIMIT_MAX = 1, 10
ANSWER_TIME_SECONDS_MIN, ANSWER_TIME_SECONDS_MAX = 15, 600
MAX_FOLLOW_UPS_MIN, MAX_FOLLOW_UPS_MAX = 0, 3


class SettingsResponse(BaseModel):
    questionLimit: int
    answerTimeSeconds: int
    maxFollowUps: int


def drop_property_defaults(schema: dict[str, Any]) -> None:
    for field_schema in schema.get("properties", {}).values():
        field_schema.pop("default", None)


class SettingsUpdateRequest(BaseModel):
    # Every field is optional (omit it to keep the stored value) but none
    # accepts null: the type is plain int, so an explicit null fails validation.
    # The None default only marks "not sent" and is hidden from the OpenAPI
    # contract so generated clients do not offer null as a value.
    model_config = ConfigDict(extra="forbid", json_schema_extra=drop_property_defaults)

    questionLimit: int = Field(
        default=None, ge=QUESTION_LIMIT_MIN, le=QUESTION_LIMIT_MAX, strict=True
    )
    answerTimeSeconds: int = Field(
        default=None,
        ge=ANSWER_TIME_SECONDS_MIN,
        le=ANSWER_TIME_SECONDS_MAX,
        strict=True,
    )
    maxFollowUps: int = Field(
        default=None, ge=MAX_FOLLOW_UPS_MIN, le=MAX_FOLLOW_UPS_MAX, strict=True
    )

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> "SettingsUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("Provide at least one setting to change.")
        return self


def settings_not_configured() -> APIError:
    # The seed in db/ always creates this row, so a missing row means the
    # database was not seeded. Retrying will not fix it.
    return APIError(
        status_code=500,
        detail="Interview settings are not configured.",
        error_code="SETTINGS_NOT_CONFIGURED",
        retryable=False,
    )


def to_response(settings: SettingsRecord) -> SettingsResponse:
    return SettingsResponse(
        questionLimit=settings.question_limit,
        answerTimeSeconds=settings.answer_time_seconds,
        maxFollowUps=settings.max_follow_ups,
    )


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
        raise settings_not_configured()
    return to_response(settings)


@router.patch(
    "",
    response_model=SettingsResponse,
    operation_id="updateSettings",
    responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
def update_settings(
    request: SettingsUpdateRequest,
    repository: SettingsRepository = Depends(get_settings_repository),
) -> SettingsResponse:
    """Change the defaults used by the next interview. Existing interviews keep theirs."""
    settings = repository.update_settings(
        SettingsUpdate(
            question_limit=request.questionLimit,
            answer_time_seconds=request.answerTimeSeconds,
            max_follow_ups=request.maxFollowUps,
        )
    )
    if settings is None:
        raise settings_not_configured()
    return to_response(settings)
