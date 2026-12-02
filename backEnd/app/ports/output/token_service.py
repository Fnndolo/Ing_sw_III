"""Output port for cryptographic JWT issuance and verification."""

from typing import Protocol

from app.domain.entities.auth import AuthContext


class TokenServicePort(Protocol):
    """Issues and verifies signed tenant-scoped access tokens."""

    def issue_token(self, context: AuthContext) -> str:
        """Return a signed access token embedding tenant_id and role."""
        ...

    def verify_token(self, token: str) -> AuthContext:
        """Validate cryptographic signature and claims, returning AuthContext."""
        ...
