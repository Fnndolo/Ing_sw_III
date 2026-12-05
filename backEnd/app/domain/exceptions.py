"""Domain exceptions for DropFlow business rule violations."""


class DomainError(Exception):
    """Base class for all domain-level errors."""


class OrderNotFoundError(DomainError):
    """Raised when an order does not exist within the active tenant scope."""


class InvalidStateTransitionError(DomainError):
    """Raised when attempting an illegal OrderStatus transition."""


class TenantAccessDeniedError(DomainError):
    """Raised when a cross-tenant operation is attempted."""


class UnknownTenantError(DomainError):
    """Raised when persisting data for a tenant that is not registered in the platform."""


class InvalidTokenError(DomainError):
    """Raised when a JWT token is malformed, expired, or cryptographically tampered."""


class InvalidDeliveryProofError(DomainError):
    """Raised when delivery signature or OTP verification fails."""


class OTPExpiredError(InvalidDeliveryProofError):
    """Raised when a delivery OTP code has expired."""
