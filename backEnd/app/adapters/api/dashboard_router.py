"""Merchant dashboard KPIs (ADMIN only)."""

from dataclasses import asdict
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Header
from pydantic import BaseModel

from app.adapters.api.auth_router import resolve_actor
from app.adapters.api.errors import HANDLED_ERRORS, to_http_error
from app.application.use_cases.dashboard import GetDashboardStatsUseCase
from app.ports.output.token_service import TokenServicePort


class StatusTotalsOut(BaseModel):
    all: int
    created: int
    in_transit: int
    delivered: int
    cancelled: int


class TodayTotalsOut(BaseModel):
    created: int
    delivered: int


class DailyPointOut(BaseModel):
    date: str
    created: int
    delivered: int


class CityCountOut(BaseModel):
    city: str
    count: int


class NeighborhoodCountOut(BaseModel):
    neighborhood: str
    count: int


class CourierStatsOut(BaseModel):
    courier_id: str
    full_name: str
    is_active: bool
    assigned_open: int
    delivered_total: int
    delivered_today: int


class DashboardStatsResponse(BaseModel):
    generated_at: datetime
    totals: StatusTotalsOut
    today: TodayTotalsOut
    success_rate: float | None
    avg_delivery_minutes: float | None
    unassigned_open: int
    daily: list[DailyPointOut]
    top_cities: list[CityCountOut]
    top_neighborhoods: list[NeighborhoodCountOut]
    couriers: list[CourierStatsOut]


def build_dashboard_router(
    stats_uc: GetDashboardStatsUseCase,
    token_service: TokenServicePort,
    allow_tenant_header: bool = True,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])

    @router.get(
        "/stats",
        response_model=DashboardStatsResponse,
        summary="KPIs, 14-day series, top cities and courier ranking for the merchant",
    )
    def dashboard_stats(
        x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-ID")] = None,
        authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    ) -> DashboardStatsResponse:
        actor = resolve_actor(x_tenant_id, authorization, token_service, allow_tenant_header)
        try:
            stats = stats_uc.execute(actor)
        except HANDLED_ERRORS as exc:
            raise to_http_error(exc) from exc
        return DashboardStatsResponse.model_validate(asdict(stats))

    return router
