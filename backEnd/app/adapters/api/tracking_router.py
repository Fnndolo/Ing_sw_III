"""Public unauthenticated tracking endpoint backed by Redis Cache-Aside."""

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel

from app.adapters.api.errors import user_facing_detail
from app.application.use_cases.public_tracking import GetPublicTrackingUseCase
from app.domain.exceptions import OrderNotFoundError


class PublicTrackingEventResponse(BaseModel):
    event_type: str
    occurred_at: str


class PublicTrackingResponse(BaseModel):
    tracking_code: str
    status: str
    city: str
    neighborhood: str
    package_description: str
    updated_at: str
    business_name: str
    created_at: str
    events: list[PublicTrackingEventResponse]


def build_tracking_router(tracking_uc: GetPublicTrackingUseCase) -> APIRouter:
    """Create public tracking router emitting X-Cache HIT/MISS header."""
    router = APIRouter(prefix="/api/v1/public/track", tags=["Public Tracking"])

    @router.get(
        "/{tracking_code}",
        response_model=PublicTrackingResponse,
        summary="Public real-time shipment lookup (no login required)",
    )
    def track_shipment(tracking_code: str, response: Response) -> PublicTrackingResponse:
        try:
            result = tracking_uc.execute(tracking_code)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=user_facing_detail(str(exc)),
            ) from exc
        except OrderNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=user_facing_detail(str(exc))
            ) from exc

        response.headers["X-Cache"] = "HIT" if result.cache_hit else "MISS"
        snap = result.snapshot
        return PublicTrackingResponse(
            tracking_code=snap.tracking_code,
            status=snap.status,
            city=snap.city,
            neighborhood=snap.neighborhood,
            package_description=snap.package_description,
            updated_at=snap.updated_at,
            business_name=snap.business_name,
            created_at=snap.created_at,
            events=[
                PublicTrackingEventResponse(
                    event_type=event.event_type, occurred_at=event.occurred_at
                )
                for event in snap.events
            ],
        )

    return router
