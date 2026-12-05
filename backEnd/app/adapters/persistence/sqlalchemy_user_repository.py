"""SQLAlchemy adapters for users and tenants (Oracle 21c XE with VPD, SQLite in tests)."""

from datetime import UTC, datetime

from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.adapters.persistence.oracle_context import (
    ORACLE_PARENT_KEY_NOT_FOUND,
    apply_login_context,
    apply_tenant_context,
)
from app.adapters.persistence.sqlalchemy_models import TenantRecord, UserRecord
from app.domain.entities.auth import UserRole
from app.domain.entities.tenant import Tenant
from app.domain.entities.user import User
from app.domain.exceptions import (
    EmailAlreadyRegisteredError,
    TenantAlreadyExistsError,
    UnknownTenantError,
)
from app.domain.value_objects.email_address import EmailAddress
from app.domain.value_objects.tenant_id import TenantId


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _user_to_domain(record: UserRecord) -> User:
    return User(
        id=record.id,
        tenant_id=TenantId(record.tenant_id),
        email=record.email,
        full_name=record.full_name,
        role=UserRole(record.role),
        password_hash=record.password_hash,
        phone=record.phone,
        is_active=bool(record.is_active),
        created_at=_ensure_utc(record.created_at),
    )


class SQLAlchemyUserRepository:
    """UserRepositoryPort; tenant scope by VPD, login lookups through the e-mail context."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def save(self, user: User) -> User:
        with self._session_factory() as session:
            apply_tenant_context(session, self._engine, str(user.tenant_id))
            record = UserRecord(
                id=user.id,
                tenant_id=str(user.tenant_id),
                email=user.email,
                full_name=user.full_name,
                phone=user.phone,
                role=user.role.value,
                password_hash=user.password_hash,
                is_active=user.is_active,
                created_at=user.created_at,
            )
            session.add(record)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                if ORACLE_PARENT_KEY_NOT_FOUND in str(exc.orig):
                    raise UnknownTenantError(
                        f"Tenant '{user.tenant_id}' is not registered in DropFlow."
                    ) from exc
                raise EmailAlreadyRegisteredError(
                    f"Email '{user.email}' is already registered."
                ) from exc
            return _user_to_domain(record)

    def update(self, user: User) -> User:
        with self._session_factory() as session:
            apply_tenant_context(session, self._engine, str(user.tenant_id))
            record = session.scalar(
                select(UserRecord).where(
                    UserRecord.tenant_id == str(user.tenant_id),
                    UserRecord.id == user.id,
                )
            )
            if record is None:
                raise KeyError(f"User {user.id} not found for tenant {user.tenant_id}")
            record.full_name = user.full_name
            record.phone = user.phone
            record.is_active = user.is_active
            session.commit()
            return _user_to_domain(record)

    def get_by_id(self, tenant_id: TenantId, user_id: str) -> User | None:
        with self._session_factory() as session:
            apply_tenant_context(session, self._engine, str(tenant_id))
            record = session.scalar(
                select(UserRecord).where(
                    UserRecord.tenant_id == str(tenant_id),
                    UserRecord.id == user_id,
                )
            )
            return _user_to_domain(record) if record is not None else None

    def get_by_email(self, email: str) -> User | None:
        try:
            normalized = str(EmailAddress(email))
        except ValueError:
            return None
        with self._session_factory() as session:
            apply_login_context(session, self._engine, normalized)
            record = session.scalar(select(UserRecord).where(UserRecord.email == normalized))
            return _user_to_domain(record) if record is not None else None

    def list_by_tenant(self, tenant_id: TenantId, role: UserRole | None = None) -> list[User]:
        with self._session_factory() as session:
            apply_tenant_context(session, self._engine, str(tenant_id))
            stmt = select(UserRecord).where(UserRecord.tenant_id == str(tenant_id))
            if role is not None:
                stmt = stmt.where(UserRecord.role == role.value)
            stmt = stmt.order_by(UserRecord.full_name, UserRecord.id)
            return [_user_to_domain(rec) for rec in session.scalars(stmt).all()]


class SQLAlchemyTenantRepository:
    """TenantRepositoryPort (dropflow.tenants has no VPD policy)."""

    def __init__(self, engine: Engine) -> None:
        self._session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    @staticmethod
    def _to_domain(record: TenantRecord) -> Tenant:
        return Tenant(
            tenant_id=TenantId(record.tenant_id),
            business_name=record.business_name,
            contact_email=record.contact_email,
            is_active=bool(record.is_active),
            created_at=_ensure_utc(record.created_at),
        )

    def save(self, tenant: Tenant) -> Tenant:
        with self._session_factory() as session:
            record = TenantRecord(
                tenant_id=str(tenant.tenant_id),
                business_name=tenant.business_name,
                contact_email=tenant.contact_email,
                is_active=tenant.is_active,
                created_at=tenant.created_at,
            )
            session.add(record)
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise TenantAlreadyExistsError(
                    f"Tenant '{tenant.tenant_id}' already exists."
                ) from exc
            return self._to_domain(record)

    def get(self, tenant_id: TenantId) -> Tenant | None:
        with self._session_factory() as session:
            record = session.get(TenantRecord, str(tenant_id))
            return self._to_domain(record) if record is not None else None
