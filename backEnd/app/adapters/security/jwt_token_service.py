"""PyJWT adapter implementing HS256 signed tokens with strict tenant claims."""

from datetime import UTC, datetime, timedelta

import jwt
from jwt import InvalidTokenError as PyJWTError

from app.domain.entities.auth import AuthContext, UserRole
from app.domain.exceptions import InvalidTokenError
from app.domain.value_objects.tenant_id import TenantId


class JWTTokenService:
    """Issues and verifies HS256 JWT tokens binding subject, tenant_id, and role."""

    def __init__(
        self,
        secret_key: str,
        algorithm: str = "HS256",
        expire_minutes: int = 60,
    ) -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._expire_minutes = expire_minutes

    def issue_token(self, context: AuthContext) -> str:
        now = datetime.now(UTC)
        payload = {
            "sub": context.subject,
            "tenant_id": str(context.tenant_id),
            "role": context.role.value,
            "name": context.display_name,
            "iat": now,
            "exp": now + timedelta(minutes=self._expire_minutes),
        }
        return str(jwt.encode(payload, self._secret_key, algorithm=self._algorithm))

    def verify_token(self, token: str) -> AuthContext:
        try:
            decoded = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                options={"require": ["sub", "tenant_id", "role", "exp"]},
            )
            return AuthContext(
                subject=str(decoded["sub"]),
                tenant_id=TenantId(str(decoded["tenant_id"])),
                role=UserRole(str(decoded["role"])),
                display_name=str(decoded.get("name") or ""),
            )
        except (PyJWTError, KeyError, ValueError) as exc:
            raise InvalidTokenError("Invalid or tampered authentication token.") from exc
