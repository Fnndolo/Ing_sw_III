"""FastAPI composition root for DropFlow API."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.api.auth_router import build_auth_router
from app.adapters.api.health_router import build_health_router
from app.adapters.api.orders_router import build_orders_router
from app.adapters.api.tracking_router import build_tracking_router
from app.adapters.cache.in_memory_cache_adapter import InMemoryCacheAdapter
from app.adapters.cache.redis_cache_adapter import RedisCacheAdapter
from app.adapters.observability.prometheus_metrics import attach_prometheus_metrics
from app.adapters.persistence.in_memory_order_repository import InMemoryOrderRepository
from app.adapters.persistence.memory_probe import StaticServiceProbe, TcpServiceProbe
from app.adapters.persistence.oracle_engine import build_oracle_url, create_oracle_engine
from app.adapters.persistence.oracle_order_repository import SQLAlchemyOrderRepository
from app.adapters.qr.segno_qr_generator import SegnoQRGenerator
from app.adapters.security.jwt_token_service import JWTTokenService
from app.application.use_cases.check_health import CheckHealthUseCase
from app.application.use_cases.deliver_order import (
    DeliverOrderUseCase,
    IssueDeliveryOTPUseCase,
)
from app.application.use_cases.generate_waybill import GenerateWaybillUseCase
from app.application.use_cases.manage_orders import (
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
    UpdateOrderStatusUseCase,
)
from app.application.use_cases.public_tracking import GetPublicTrackingUseCase
from app.config import Settings, get_settings
from app.ports.output.cache_port import CachePort
from app.ports.output.order_repository import OrderRepositoryPort
from app.ports.output.qr_generator import QRGeneratorPort
from app.ports.output.service_probe import ServiceProbeOutputPort
from app.ports.output.token_service import TokenServicePort


def build_order_repository(cfg: Settings) -> OrderRepositoryPort:
    """Select the persistence adapter: Oracle 21c XE or in-memory (tests/CI default)."""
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
        return SQLAlchemyOrderRepository(engine)
    return InMemoryOrderRepository()


def create_app(
    settings: Settings | None = None,
    service_probe: ServiceProbeOutputPort | None = None,
    order_repository: OrderRepositoryPort | None = None,
    cache: CachePort | None = None,
    qr_generator: QRGeneratorPort | None = None,
    token_service: TokenServicePort | None = None,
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
    repo = order_repository or build_order_repository(cfg)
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
    )

    health_use_case = CheckHealthUseCase(
        service_name=cfg.app_name,
        version=cfg.app_version,
        environment=cfg.app_env,
        probe=probe,
    )
    create_order_uc = CreateOrderUseCase(repository=repo)
    list_orders_uc = ListOrdersUseCase(repository=repo)
    get_order_uc = GetOrderUseCase(repository=repo)
    update_status_uc = UpdateOrderStatusUseCase(repository=repo, cache=cache_adapter)
    waybill_uc = GenerateWaybillUseCase(
        repository=repo,
        qr_generator=qr_adapter,
        public_tracking_base_url=cfg.public_tracking_base_url,
    )
    issue_otp_uc = IssueDeliveryOTPUseCase(repository=repo)
    deliver_order_uc = DeliverOrderUseCase(repository=repo, cache=cache_adapter)
    public_tracking_uc = GetPublicTrackingUseCase(
        repository=repo,
        cache=cache_adapter,
        ttl_seconds=cfg.redis_ttl_seconds,
    )

    app.include_router(build_health_router(health_use_case))
    app.include_router(build_auth_router(jwt_adapter))
    app.include_router(
        build_orders_router(
            create_uc=create_order_uc,
            list_uc=list_orders_uc,
            get_uc=get_order_uc,
            update_status_uc=update_status_uc,
            waybill_uc=waybill_uc,
            issue_otp_uc=issue_otp_uc,
            deliver_uc=deliver_order_uc,
            token_service=jwt_adapter,
        )
    )
    app.include_router(build_tracking_router(public_tracking_uc))
    attach_prometheus_metrics(app)

    return app


app = create_app()
