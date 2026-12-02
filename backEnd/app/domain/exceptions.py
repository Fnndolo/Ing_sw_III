"""Domain exceptions for DropFlow business rule violations."""


class DomainError(Exception):
    """Base class for all domain-level errors."""


class OrderNotFoundError(DomainError):
    """Raised when an order does not exist within the active tenant scope."""


class InvalidStateTransitionError(DomainError):
    """Raised when attempting an illegal OrderStatus transition."""


class TenantAccessDeniedError(DomainError):
    """Raised when a cross-tenant operation is attempted."""
