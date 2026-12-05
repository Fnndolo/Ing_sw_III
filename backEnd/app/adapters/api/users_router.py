"""Merchant team administration: couriers and administrators (ADMIN only)."""

from typing import Annotated

from fastapi import APIRouter, Header, Query, status
from pydantic import BaseModel, Field

from app.adapters.api.auth_router import resolve_actor
from app.adapters.api.errors import HANDLED_ERRORS, to_http_error
from app.adapters.api.schemas import UserOut
from app.application.use_cases.manage_users import (
    CreateUserCommand,
    CreateUserUseCase,
    ListUsersUseCase,
    UpdateUserCommand,
    UpdateUserUseCase,
)
from app.domain.entities.auth import UserRole
from app.ports.output.token_service import TokenServicePort


class CreateUserRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=30)
    role: UserRole = UserRole.COURIER


class UpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None


OptionalTenantHeader = Annotated[str | None, Header(alias="X-Tenant-ID")]
OptionalAuthHeader = Annotated[str | None, Header(alias="Authorization")]


def build_users_router(
    list_uc: ListUsersUseCase,
    create_uc: CreateUserUseCase,
    update_uc: UpdateUserUseCase,
    token_service: TokenServicePort,
    allow_tenant_header: bool = True,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/users", tags=["Team"])

    @router.get("", response_model=list[UserOut], summary="List the merchant's users")
    def list_users(
        role: Annotated[UserRole | None, Query()] = None,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> list[UserOut]:
        actor = resolve_actor(x_tenant_id, authorization, token_service, allow_tenant_header)
        try:
            return [UserOut.from_domain(user) for user in list_uc.execute(actor, role)]
        except HANDLED_ERRORS as exc:
            raise to_http_error(exc) from exc

    @router.post(
        "",
        response_model=UserOut,
        status_code=status.HTTP_201_CREATED,
        summary="Create a courier (default) or administrator account",
    )
    def create_user(
        payload: CreateUserRequest,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> UserOut:
        actor = resolve_actor(x_tenant_id, authorization, token_service, allow_tenant_header)
        try:
            user = create_uc.execute(
                actor,
                CreateUserCommand(
                    full_name=payload.full_name,
                    email=payload.email,
                    password=payload.password,
                    phone=payload.phone,
                    role=payload.role,
                ),
            )
        except HANDLED_ERRORS as exc:
            raise to_http_error(exc) from exc
        return UserOut.from_domain(user)

    @router.patch(
        "/{user_id}",
        response_model=UserOut,
        summary="Update name/phone or activate/deactivate a user",
    )
    def update_user(
        user_id: str,
        payload: UpdateUserRequest,
        x_tenant_id: OptionalTenantHeader = None,
        authorization: OptionalAuthHeader = None,
    ) -> UserOut:
        actor = resolve_actor(x_tenant_id, authorization, token_service, allow_tenant_header)
        try:
            user = update_uc.execute(
                actor,
                user_id,
                UpdateUserCommand(
                    full_name=payload.full_name,
                    phone=payload.phone,
                    is_active=payload.is_active,
                ),
            )
        except HANDLED_ERRORS as exc:
            raise to_http_error(exc) from exc
        return UserOut.from_domain(user)

    return router
