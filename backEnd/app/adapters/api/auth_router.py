"""Authentication and RBAC endpoints (US-12)."""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, Field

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


class AuthMeResponse(BaseModel):
    subject: str
    tenant_id: str
    role: UserRole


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
            detail=str(exc),
        ) from exc


def resolve_tenant_id(
    x_tenant_id: str | None,
    authorization: str | None,
    token_service: TokenServicePort,
) -> str:
    """Resolve active tenant enforcing cryptographic JWT binding when Bearer token is present."""
    auth_ctx = extract_bearer_context(authorization, token_service)
    if auth_ctx is not None:
        jwt_tenant = str(auth_ctx.tenant_id)
        if x_tenant_id is not None and x_tenant_id.strip().lower() != jwt_tenant:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="X-Tenant-ID header does not match authenticated JWT tenant_id.",
            )
        return jwt_tenant

    if not x_tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token or X-Tenant-ID header.",
        )
    return x_tenant_id


def build_auth_router(token_service: TokenServicePort) -> APIRouter:
    """Build JWT issuance, identity inspection, and RBAC-protected admin routes."""
    router = APIRouter(tags=["Auth & Security"])

    @router.post(
        "/api/v1/auth/token",
        response_model=TokenResponse,
        summary="Issue a signed JWT with tenant_id and role claims",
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
        summary="Return verified identity and tenant context from JWT",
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
        return AuthMeResponse(
            subject=ctx.subject,
            tenant_id=str(ctx.tenant_id),
            role=ctx.role,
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
