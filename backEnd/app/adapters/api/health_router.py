"""HTTP adapter for service health endpoints."""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.ports.input.health_check import HealthCheckInputPort


class DependencyHealthResponse(BaseModel):
    name: str
    status: str
    detail: str


class SystemHealthResponse(BaseModel):
    service: str
    version: str
    environment: str
    status: str
    checked_at: datetime
    dependencies: list[DependencyHealthResponse]


def build_health_router(use_case: HealthCheckInputPort) -> APIRouter:
    """Create a FastAPI router bound to the HealthCheckInputPort."""
    router = APIRouter(tags=["Health"])

    def _serialize() -> SystemHealthResponse:
        snapshot = use_case.execute()
        return SystemHealthResponse(
            service=snapshot.service,
            version=snapshot.version,
            environment=snapshot.environment,
            status=snapshot.status.value,
            checked_at=snapshot.checked_at,
            dependencies=[
                DependencyHealthResponse(
                    name=dep.name,
                    status=dep.status.value,
                    detail=dep.detail,
                )
                for dep in snapshot.dependencies
            ],
        )

    @router.get(
        "/health",
        response_model=SystemHealthResponse,
        summary="Liveness & readiness check",
    )
    def health() -> SystemHealthResponse:
        return _serialize()

    @router.get(
        "/api/v1/health",
        response_model=SystemHealthResponse,
        summary="Versioned API health check",
    )
    def api_v1_health() -> SystemHealthResponse:
        return _serialize()

    return router
