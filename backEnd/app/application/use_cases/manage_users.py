"""Merchant user administration: couriers and additional administrators."""

from dataclasses import dataclass

from app.application.actor import Actor, require_admin
from app.application.use_cases.auth import EMAIL_TAKEN, validate_password
from app.domain.entities.auth import UserRole
from app.domain.entities.user import User
from app.domain.exceptions import (
    EmailAlreadyRegisteredError,
    SelfDeactivationError,
    UserNotFoundError,
)
from app.domain.value_objects.email_address import EmailAddress
from app.domain.value_objects.tenant_id import TenantId
from app.ports.output.password_hasher import PasswordHasherPort
from app.ports.output.user_repository import UserRepositoryPort


class ListUsersUseCase:
    def __init__(self, users: UserRepositoryPort) -> None:
        self._users = users

    def execute(self, actor: Actor, role: UserRole | None = None) -> list[User]:
        require_admin(actor)
        return self._users.list_by_tenant(TenantId(actor.tenant_id), role)


@dataclass(frozen=True, slots=True)
class CreateUserCommand:
    full_name: str
    email: str
    password: str
    phone: str | None = None
    role: UserRole = UserRole.COURIER


class CreateUserUseCase:
    def __init__(self, users: UserRepositoryPort, hasher: PasswordHasherPort) -> None:
        self._users = users
        self._hasher = hasher

    def execute(self, actor: Actor, cmd: CreateUserCommand) -> User:
        require_admin(actor)
        email = str(EmailAddress(cmd.email))
        validate_password(cmd.password)
        user = User(
            tenant_id=TenantId(actor.tenant_id),
            email=email,
            full_name=cmd.full_name,
            role=cmd.role,
            password_hash=self._hasher.hash(cmd.password),
            phone=cmd.phone,
        )
        if self._users.get_by_email(email) is not None:
            raise EmailAlreadyRegisteredError(EMAIL_TAKEN)
        return self._users.save(user)


@dataclass(frozen=True, slots=True)
class UpdateUserCommand:
    full_name: str | None = None
    phone: str | None = None
    is_active: bool | None = None


class UpdateUserUseCase:
    def __init__(self, users: UserRepositoryPort) -> None:
        self._users = users

    def execute(self, actor: Actor, user_id: str, cmd: UpdateUserCommand) -> User:
        require_admin(actor)
        user = self._users.get_by_id(TenantId(actor.tenant_id), user_id)
        if user is None:
            raise UserNotFoundError("El usuario no existe en este comercio.")
        if cmd.is_active is False and user.id == actor.user_id:
            raise SelfDeactivationError("No puedes desactivar tu propia cuenta.")
        user.update_profile(full_name=cmd.full_name, phone=cmd.phone)
        if cmd.is_active is not None:
            user.set_active(cmd.is_active)
        return self._users.update(user)


class UserDirectory:
    """Display names of a tenant's users, to label couriers in order responses."""

    def __init__(self, users: UserRepositoryPort) -> None:
        self._users = users

    def names(self, tenant_id: str) -> dict[str, str]:
        return {u.id: u.full_name for u in self._users.list_by_tenant(TenantId(tenant_id))}
