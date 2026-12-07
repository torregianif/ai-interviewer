from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.errors import ErrorResponse
from app.repositories.roles import RoleRepository, get_role_repository

router = APIRouter(prefix="/roles", tags=["roles"])


class RoleItem(BaseModel):
    id: UUID
    name: str


class RoleListResponse(BaseModel):
    items: list[RoleItem]


@router.get(
    "",
    response_model=RoleListResponse,
    operation_id="getRoles",
    responses={500: {"model": ErrorResponse}},
)
def get_roles(
    repository: RoleRepository = Depends(get_role_repository),
) -> RoleListResponse:
    roles = repository.list_roles()
    return RoleListResponse(
        items=[RoleItem(id=role.id, name=role.name) for role in roles]
    )
