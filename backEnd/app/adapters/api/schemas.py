"""Pydantic response models shared by several routers."""

from datetime import datetime

from pydantic import BaseModel

from app.application.use_cases.auth import AuthenticatedUser
from app.domain.entities.auth import UserRole
from app.domain.entities.user import User


class UserOut(BaseModel):
    id: str
    tenant_id: str
    email: str
    full_name: str
    role: UserRole
    phone: str | None
    is_active: bool
    created_at: datetime

    @classmethod
    def from_domain(cls, user: User) -> "UserOut":
        return cls(
            id=user.id,
            tenant_id=str(user.tenant_id),
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            phone=user.phone,
            is_active=user.is_active,
            created_at=user.created_at,
        )


class SessionUserOut(UserOut):
    business_name: str

    @classmethod
    def from_authenticated(cls, authenticated: AuthenticatedUser) -> "SessionUserOut":
        base = UserOut.from_domain(authenticated.user)
        return cls(**base.model_dump(), business_name=authenticated.business_name)


class SessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: SessionUserOut
