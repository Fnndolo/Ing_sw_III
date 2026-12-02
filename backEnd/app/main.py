"""FastAPI composition root for DropFlow API."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.api.health_router import build_health_router
from app.adapters.persistence.memory_probe import StaticServiceProbe, TcpServiceProbe
from app.application.use_cases.check_health import CheckHealthUseCase
from app.config import Settings, get_settings
from app.ports.output.service_probe import ServiceProbeOutputPort


def create_app(
    settings: Settings | None = None,
    service_probe: ServiceProbeOutputPort | None = None,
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
    app.include_router(build_health_router(health_use_case))

    return app


app = create_app()
