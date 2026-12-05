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


class InvalidCredentialsError(DomainError):
    """Raised when an e-mail/password pair does not match an account."""


class InactiveAccountError(DomainError):
    """Raised when a deactivated user (or tenant) tries to sign in."""


class EmailAlreadyRegisteredError(DomainError):
    """Raised when an e-mail is already used by another account (globally unique)."""


class TenantAlreadyExistsError(DomainError):
    """Raised when registering a merchant whose tenant identifier is taken."""


class UserNotFoundError(DomainError):
    """Raised when a user does not exist within the active tenant scope."""


class CourierUnavailableError(DomainError):
    """Raised when assigning an order to a deactivated courier."""


class InvalidCourierError(DomainError):
    """Raised when assigning an order to a user that is not a courier."""


class PermissionDeniedError(DomainError):
    """Raised when the authenticated role is not allowed to perform an action."""


class SelfDeactivationError(DomainError):
    """Raised when an administrator tries to deactivate their own account."""
