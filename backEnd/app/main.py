"""FastAPI composition root for DropFlow API."""

from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.api.auth_router import build_auth_router
from app.adapters.api.dashboard_router import build_dashboard_router
from app.adapters.api.health_router import build_health_router
from app.adapters.api.orders_router import build_orders_router
from app.adapters.api.tracking_router import build_tracking_router
from app.adapters.api.users_router import build_users_router
from app.adapters.cache.in_memory_cache_adapter import InMemoryCacheAdapter
from app.adapters.cache.redis_cache_adapter import RedisCacheAdapter
from app.adapters.demo.demo_seed import seed_demo_dataset
from app.adapters.observability.prometheus_metrics import attach_prometheus_metrics
from app.adapters.persistence.in_memory_order_repository import InMemoryOrderRepository
from app.adapters.persistence.in_memory_user_repository import (
    InMemoryTenantRepository,
    InMemoryUserRepository,
)
from app.adapters.persistence.memory_probe import StaticServiceProbe, TcpServiceProbe
from app.adapters.persistence.oracle_engine import build_oracle_url, create_oracle_engine
from app.adapters.persistence.oracle_order_repository import SQLAlchemyOrderRepository
from app.adapters.persistence.sqlalchemy_user_repository import (
    SQLAlchemyTenantRepository,
    SQLAlchemyUserRepository,
)
from app.adapters.qr.segno_qr_generator import SegnoQRGenerator
from app.adapters.security.jwt_token_service import JWTTokenService
from app.adapters.security.scrypt_password_hasher import ScryptPasswordHasher
from app.application.use_cases.auth import (
    GetSessionUserUseCase,
    LoginUseCase,
    RegisterMerchantUseCase,
)
from app.application.use_cases.check_health import CheckHealthUseCase
from app.application.use_cases.dashboard import GetDashboardStatsUseCase
from app.application.use_cases.deliver_order import (
    DeliverOrderUseCase,
    GetDeliveryProofUseCase,
    IssueDeliveryOTPUseCase,
)
from app.application.use_cases.generate_waybill import GenerateWaybillUseCase
from app.application.use_cases.manage_orders import (
    AssignCourierUseCase,
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
    UpdateOrderStatusUseCase,
)
from app.application.use_cases.manage_users import (
    CreateUserUseCase,
    ListUsersUseCase,
    UpdateUserUseCase,
    UserDirectory,
)
from app.application.use_cases.public_tracking import GetPublicTrackingUseCase
from app.config import Settings, get_settings
from app.ports.output.cache_port import CachePort
from app.ports.output.order_repository import OrderRepositoryPort
from app.ports.output.password_hasher import PasswordHasherPort
from app.ports.output.qr_generator import QRGeneratorPort
from app.ports.output.service_probe import ServiceProbeOutputPort
from app.ports.output.tenant_repository import TenantRepositoryPort
from app.ports.output.token_service import TokenServicePort
from app.ports.output.user_repository import UserRepositoryPort


@dataclass(frozen=True, slots=True)
class Persistence:
    """Repositories of one storage backend, sharing a single engine/pool."""

    orders: OrderRepositoryPort
    users: UserRepositoryPort
    tenants: TenantRepositoryPort
    is_memory: bool


def build_persistence(cfg: Settings) -> Persistence:
    """Select the persistence adapters: Oracle 21c XE or in-memory (tests/CI default)."""
    if cfg.storage_backend == "oracle":
        engine = create_oracle_engine(
            build_oracle_url(
                host=cfg.oracle_host,
                port=cfg.oracle_port,
                service_name=cfg.oracle_service_name,
                user=cfg.oracle_user,
                password=cfg.oracle_password,
            ),
            pool_size=cfg.oracle_pool_size,
            max_overflow=cfg.oracle_max_overflow,
        )
        return Persistence(
            orders=SQLAlchemyOrderRepository(engine),
            users=SQLAlchemyUserRepository(engine),
            tenants=SQLAlchemyTenantRepository(engine),
            is_memory=False,
        )
    return Persistence(
        orders=InMemoryOrderRepository(),
        users=InMemoryUserRepository(),
        tenants=InMemoryTenantRepository(),
        is_memory=True,
    )


def build_order_repository(cfg: Settings) -> OrderRepositoryPort:
    """Order adapter of the configured backend (kept for callers that only need orders)."""
    return build_persistence(cfg).orders


def create_app(
    settings: Settings | None = None,
    service_probe: ServiceProbeOutputPort | None = None,
    order_repository: OrderRepositoryPort | None = None,
    cache: CachePort | None = None,
    qr_generator: QRGeneratorPort | None = None,
    token_service: TokenServicePort | None = None,
    user_repository: UserRepositoryPort | None = None,
    tenant_repository: TenantRepositoryPort | None = None,
    password_hasher: PasswordHasherPort | None = None,
) -> FastAPI:
    """Build and wire the FastAPI application following Hexagonal Architecture."""
    cfg = settings or get_settings()
    probe = service_probe or (
        StaticServiceProbe()
        if cfg.app_env == "test"
        else TcpServiceProbe(
            oracle_host=cfg.oracle_host,
            oracle_port=cfg.oracle_port,
            redis_host=cfg.redis_host,
            redis_port=cfg.redis_port,
        )
    )
    # Engines are lazy (no connection until first use), so building the defaults is cheap
    # even when a test injects every repository.
    persistence = build_persistence(cfg)
    repo = order_repository or persistence.orders
    users = user_repository or persistence.users
    tenants = tenant_repository or persistence.tenants
    hasher = password_hasher or ScryptPasswordHasher()
    cache_adapter = cache or (
        InMemoryCacheAdapter()
        if cfg.app_env == "test"
        else RedisCacheAdapter(
            host=cfg.redis_host,
            port=cfg.redis_port,
            db=cfg.redis_db,
        )
    )
    qr_adapter = qr_generator or SegnoQRGenerator()
    jwt_adapter = token_service or JWTTokenService(
        secret_key=cfg.jwt_secret_key,
        algorithm=cfg.jwt_algorithm,
        expire_minutes=cfg.jwt_access_token_expire_minutes,
    )

    if persistence.is_memory and order_repository is None and cfg.should_seed_demo_data:
        seed_demo_dataset(tenants, users, repo, hasher)

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description=(
            "DropFlow SaaS multitenant last-mile delivery API built with FastAPI "
            "and Hexagonal Architecture."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Total-Count", "X-Cache"],
    )

    # Header-only tenant access (no JWT) and password-less tokens are for tests/K6 only.
    allow_tenant_header = not cfg.is_production

    health_use_case = CheckHealthUseCase(
        service_name=cfg.app_name,
        version=cfg.app_version,
        environment=cfg.app_env,
        probe=probe,
    )
    directory = UserDirectory(users)
    public_tracking_uc = GetPublicTrackingUseCase(
        repository=repo,
        cache=cache_adapter,
        ttl_seconds=cfg.redis_ttl_seconds,
        tenants=tenants,
    )

    app.include_router(build_health_router(health_use_case))
    app.include_router(
        build_auth_router(
            token_service=jwt_adapter,
            login_uc=LoginUseCase(users, tenants, hasher),
            register_uc=RegisterMerchantUseCase(users, tenants, hasher),
            session_uc=GetSessionUserUseCase(users, tenants),
            token_ttl_seconds=cfg.jwt_access_token_expire_minutes * 60,
            enable_dev_token_endpoint=not cfg.is_production,
        )
    )
    app.include_router(
        build_orders_router(
            create_uc=CreateOrderUseCase(repository=repo),
            list_uc=ListOrdersUseCase(repository=repo),
            get_uc=GetOrderUseCase(repository=repo),
            update_status_uc=UpdateOrderStatusUseCase(
                repository=repo, cache=cache_adapter, users=users
            ),
            waybill_uc=GenerateWaybillUseCase(
                repository=repo,
                qr_generator=qr_adapter,
                public_tracking_base_url=cfg.public_tracking_base_url,
                tenants=tenants,
            ),
            issue_otp_uc=IssueDeliveryOTPUseCase(repository=repo),
            deliver_uc=DeliverOrderUseCase(repository=repo, cache=cache_adapter, users=users),
            token_service=jwt_adapter,
            assign_uc=AssignCourierUseCase(repository=repo, users=users, cache=cache_adapter),
            proof_uc=GetDeliveryProofUseCase(repository=repo, users=users),
            directory=directory,
            allow_tenant_header=allow_tenant_header,
        )
    )
    app.include_router(
        build_users_router(
            list_uc=ListUsersUseCase(users),
            create_uc=CreateUserUseCase(users, hasher),
            update_uc=UpdateUserUseCase(users),
            token_service=jwt_adapter,
            allow_tenant_header=allow_tenant_header,
        )
    )
    app.include_router(
        build_dashboard_router(
            stats_uc=GetDashboardStatsUseCase(
                orders=repo,
                users=users,
                utc_offset_hours=cfg.business_utc_offset_hours,
            ),
            token_service=jwt_adapter,
            allow_tenant_header=allow_tenant_header,
        )
    )
    app.include_router(build_tracking_router(public_tracking_uc))
    attach_prometheus_metrics(app)

    return app


app = create_app()
