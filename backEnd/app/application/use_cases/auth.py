"""Sign-in, merchant self-registration and session lookup (US-12)."""

from dataclasses import dataclass

from app.domain.entities.auth import UserRole
from app.domain.entities.tenant import Tenant
from app.domain.entities.user import User
from app.domain.exceptions import (
    EmailAlreadyRegisteredError,
    InactiveAccountError,
    InvalidCredentialsError,
    TenantAlreadyExistsError,
)
from app.domain.value_objects.email_address import EmailAddress
from app.domain.value_objects.tenant_id import TenantId
from app.ports.output.password_hasher import PasswordHasherPort
from app.ports.output.tenant_repository import TenantRepositoryPort
from app.ports.output.user_repository import UserRepositoryPort

INVALID_CREDENTIALS = "Correo o contraseña incorrectos."
INACTIVE_ACCOUNT = "Tu cuenta está desactivada. Contacta al administrador del comercio."
EMAIL_TAKEN = "Ese correo ya está registrado."
TENANT_TAKEN = "Ese identificador de comercio ya está en uso."


def validate_password(password: str) -> None:
    """Minimum policy: 8-128 characters with at least one letter and one digit."""
    if not (
        8 <= len(password) <= 128
        and any(ch.isalpha() for ch in password)
        and any(ch.isdigit() for ch in password)
    ):
        raise ValueError(
            "La contraseña debe tener entre 8 y 128 caracteres e incluir letras y números."
        )


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """User plus the merchant display name, returned to start a session."""

    user: User
    business_name: str


class LoginUseCase:
    """Verify e-mail and password; the error never reveals which one was wrong."""

    def __init__(
        self,
        users: UserRepositoryPort,
        tenants: TenantRepositoryPort,
        hasher: PasswordHasherPort,
    ) -> None:
        self._users = users
        self._tenants = tenants
        self._hasher = hasher
        self._timing_guard_hash: str | None = None

    def _equalize_timing(self, password: str) -> None:
        # Unknown e-mails still pay for one hash, so response time does not leak accounts.
        if self._timing_guard_hash is None:
            self._timing_guard_hash = self._hasher.hash("dropflow-timing-guard-1")
        self._hasher.verify(password, self._timing_guard_hash)

    def execute(self, email: str, password: str) -> AuthenticatedUser:
        user = self._users.get_by_email(email)
        if user is None:
            self._equalize_timing(password)
            raise InvalidCredentialsError(INVALID_CREDENTIALS)
        if not self._hasher.verify(password, user.password_hash):
            raise InvalidCredentialsError(INVALID_CREDENTIALS)
        tenant = self._tenants.get(user.tenant_id)
        if not user.is_active or (tenant is not None and not tenant.is_active):
            raise InactiveAccountError(INACTIVE_ACCOUNT)
        business_name = tenant.business_name if tenant is not None else str(user.tenant_id)
        return AuthenticatedUser(user=user, business_name=business_name)


@dataclass(frozen=True, slots=True)
class RegisterMerchantCommand:
    business_name: str
    tenant_id: str
    full_name: str
    email: str
    password: str
    phone: str | None = None


class RegisterMerchantUseCase:
    """Create a new tenant and its first ADMIN user (self-service sign-up)."""

    def __init__(
        self,
        users: UserRepositoryPort,
        tenants: TenantRepositoryPort,
        hasher: PasswordHasherPort,
    ) -> None:
        self._users = users
        self._tenants = tenants
        self._hasher = hasher

    def execute(self, cmd: RegisterMerchantCommand) -> AuthenticatedUser:
        tenant_id = TenantId(cmd.tenant_id)
        email = str(EmailAddress(cmd.email))
        validate_password(cmd.password)
        tenant = Tenant(tenant_id=tenant_id, business_name=cmd.business_name, contact_email=email)
        # Build (and validate) the admin before writing anything.
        admin = User(
            tenant_id=tenant_id,
            email=email,
            full_name=cmd.full_name,
            role=UserRole.ADMIN,
            password_hash=self._hasher.hash(cmd.password),
            phone=cmd.phone,
        )
        if self._tenants.get(tenant_id) is not None:
            raise TenantAlreadyExistsError(TENANT_TAKEN)
        if self._users.get_by_email(email) is not None:
            raise EmailAlreadyRegisteredError(EMAIL_TAKEN)

        saved_tenant = self._tenants.save(tenant)
        saved_admin = self._users.save(admin)
        return AuthenticatedUser(user=saved_admin, business_name=saved_tenant.business_name)


class GetSessionUserUseCase:
    """Resolve the user behind a verified token (None for tokens without an account)."""

    def __init__(self, users: UserRepositoryPort, tenants: TenantRepositoryPort) -> None:
        self._users = users
        self._tenants = tenants

    def execute(self, tenant_id: str, user_id: str) -> AuthenticatedUser | None:
        tenant_key = TenantId(tenant_id)
        user = self._users.get_by_id(tenant_key, user_id)
        if user is None:
            return None
        if not user.is_active:
            raise InactiveAccountError(INACTIVE_ACCOUNT)
        tenant = self._tenants.get(tenant_key)
        business_name = tenant.business_name if tenant is not None else str(tenant_key)
        return AuthenticatedUser(user=user, business_name=business_name)
