"""Authentication, merchant sign-up and RBAC endpoints (US-12)."""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, Field

from app.adapters.api.errors import HANDLED_ERRORS, to_http_error, user_facing_detail
from app.adapters.api.schemas import SessionResponse, SessionUserOut
from app.application.actor import Actor
from app.application.use_cases.auth import (
    AuthenticatedUser,
    GetSessionUserUseCase,
    LoginUseCase,
    RegisterMerchantCommand,
    RegisterMerchantUseCase,
)
from app.domain.entities.auth import AuthContext, UserRole
from app.domain.exceptions import InvalidTokenError
from app.domain.value_objects.tenant_id import TenantId
from app.ports.output.token_service import TokenServicePort


class IssueTokenRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=80)
    tenant_id: str = Field(..., min_length=3, max_length=50)
    role: UserRole = UserRole.ADMIN


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: str
    role: UserRole


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)


class RegisterRequest(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=150)
    tenant_id: str = Field(..., min_length=3, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=30)


class AuthMeResponse(BaseModel):
    subject: str
    tenant_id: str
    role: UserRole
    user: SessionUserOut | None = None


class BillingSummaryResponse(BaseModel):
    tenant_id: str
    plan: str
    monthly_fee_cop: int
    status: str


def extract_bearer_context(
    authorization: str | None,
    token_service: TokenServicePort,
) -> AuthContext | None:
    """Parse and verify Authorization: Bearer <jwt>, raising 401 if malformed/tampered."""
    if authorization is None:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header must follow 'Bearer <token>'.",
        )
    try:
        return token_service.verify_token(parts[1].strip())
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=user_facing_detail(str(exc)),
        ) from exc


def resolve_actor(
    x_tenant_id: str | None,
    authorization: str | None,
    token_service: TokenServicePort,
    allow_tenant_header: bool = True,
) -> Actor:
    """Identify the caller. A Bearer JWT wins; X-Tenant-ID alone is the legacy mode."""
    auth_ctx = extract_bearer_context(authorization, token_service)
    if auth_ctx is not None:
        jwt_tenant = str(auth_ctx.tenant_id)
        if x_tenant_id is not None and x_tenant_id.strip().lower() != jwt_tenant:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="X-Tenant-ID header does not match authenticated JWT tenant_id.",
            )
        return Actor(
            tenant_id=jwt_tenant,
            role=auth_ctx.role,
            user_id=auth_ctx.subject,
            display_name=auth_ctx.display_name or auth_ctx.subject,
        )

    if not x_tenant_id or not allow_tenant_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token or X-Tenant-ID header.",
        )
    return Actor.integration(x_tenant_id)


def resolve_tenant_id(
    x_tenant_id: str | None,
    authorization: str | None,
    token_service: TokenServicePort,
) -> str:
    """Resolve active tenant enforcing cryptographic JWT binding when Bearer token is present."""
    return resolve_actor(x_tenant_id, authorization, token_service).tenant_id


def build_auth_router(
    token_service: TokenServicePort,
    login_uc: LoginUseCase,
    register_uc: RegisterMerchantUseCase,
    session_uc: GetSessionUserUseCase,
    token_ttl_seconds: int,
    enable_dev_token_endpoint: bool = True,
) -> APIRouter:
    """Build login/sign-up, identity inspection and RBAC-protected admin routes."""
    router = APIRouter(tags=["Auth & Security"])

    def _session(authenticated: AuthenticatedUser) -> SessionResponse:
        user = authenticated.user
        token = token_service.issue_token(
            AuthContext(
                subject=user.id,
                tenant_id=user.tenant_id,
                role=user.role,
                display_name=user.full_name,
            )
        )
        return SessionResponse(
            access_token=token,
            expires_in=token_ttl_seconds,
            user=SessionUserOut.from_authenticated(authenticated),
        )

    @router.post(
        "/api/v1/auth/login",
        response_model=SessionResponse,
        summary="Sign in with e-mail and password; returns a JWT bound to the user's tenant",
    )
    def login(payload: LoginRequest) -> SessionResponse:
        try:
            return _session(login_uc.execute(payload.email, payload.password))
        except HANDLED_ERRORS as exc:
            raise to_http_error(exc) from exc

    @router.post(
        "/api/v1/auth/register",
        response_model=SessionResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Register a new merchant (tenant) and its first ADMIN user",
    )
    def register(payload: RegisterRequest) -> SessionResponse:
        try:
            authenticated = register_uc.execute(
                RegisterMerchantCommand(
                    business_name=payload.business_name,
                    tenant_id=payload.tenant_id,
                    full_name=payload.full_name,
                    email=payload.email,
                    password=payload.password,
                    phone=payload.phone,
                )
            )
        except HANDLED_ERRORS as exc:
            raise to_http_error(exc) from exc
        return _session(authenticated)

    if enable_dev_token_endpoint:

        @router.post(
            "/api/v1/auth/token",
            response_model=TokenResponse,
            summary="[Dev/test only] Issue a signed JWT without a password",
        )
        def issue_token(payload: IssueTokenRequest) -> TokenResponse:
            try:
                ctx = AuthContext(
                    subject=payload.username,
                    tenant_id=TenantId(payload.tenant_id),
                    role=payload.role,
                )
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=str(exc),
                ) from exc

            token = token_service.issue_token(ctx)
            return TokenResponse(
                access_token=token,
                tenant_id=str(ctx.tenant_id),
                role=ctx.role,
            )

    @router.get(
        "/api/v1/auth/me",
        response_model=AuthMeResponse,
        summary="Return verified identity, tenant context and account from the JWT",
    )
    def me(
        authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    ) -> AuthMeResponse:
        ctx = extract_bearer_context(authorization, token_service)
        if ctx is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer token is required.",
            )
        try:
            authenticated = session_uc.execute(str(ctx.tenant_id), ctx.subject)
        except HANDLED_ERRORS as exc:
            error = to_http_error(exc)
            # A deactivated account invalidates its still-unexpired tokens.
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, error.detail) from exc
        return AuthMeResponse(
            subject=ctx.subject,
            tenant_id=str(ctx.tenant_id),
            role=ctx.role,
            user=SessionUserOut.from_authenticated(authenticated) if authenticated else None,
        )

    @router.get(
        "/api/v1/admin/billing-summary",
        response_model=BillingSummaryResponse,
        summary="Merchant billing summary (ADMIN role required)",
    )
    def billing_summary(
        authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    ) -> BillingSummaryResponse:
        ctx = extract_bearer_context(authorization, token_service)
        if ctx is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Bearer token is required.",
            )
        if ctx.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions: ADMIN role is required.",
            )
        return BillingSummaryResponse(
            tenant_id=str(ctx.tenant_id),
            plan="DropFlow PyME Pro",
            monthly_fee_cop=89000,
            status="ACTIVE",
        )

    return router
