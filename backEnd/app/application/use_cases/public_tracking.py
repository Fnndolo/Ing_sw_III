"""Cache-Aside use case for public package tracking without login."""

import json
from dataclasses import asdict, dataclass

from app.domain.exceptions import OrderNotFoundError
from app.domain.value_objects.tracking_code import TrackingCode
from app.ports.output.cache_port import CachePort
from app.ports.output.order_repository import OrderRepositoryPort


@dataclass(frozen=True, slots=True)
class PublicTrackingSnapshot:
    """Sanitized public shipment state (no internal tenant secrets or phone numbers)."""

    tracking_code: str
    status: str
    city: str
    neighborhood: str
    package_description: str
    updated_at: str


@dataclass(frozen=True, slots=True)
class PublicTrackingResult:
    """Tracking response annotated with cache-hit telemetry."""

    snapshot: PublicTrackingSnapshot
    cache_hit: bool


class GetPublicTrackingUseCase:
    """Retrieve public shipment status using the Cache-Aside pattern."""

    def __init__(
        self,
        repository: OrderRepositoryPort,
        cache: CachePort,
        ttl_seconds: int = 300,
    ) -> None:
        self._repository = repository
        self._cache = cache
        self._ttl_seconds = ttl_seconds

    def execute(self, raw_tracking_code: str) -> PublicTrackingResult:
        tracking_code = TrackingCode(raw_tracking_code)
        cache_key = f"track:{tracking_code}"

        cached = self._cache.get(cache_key)
        if cached is not None:
            data = json.loads(cached)
            return PublicTrackingResult(
                snapshot=PublicTrackingSnapshot(**data),
                cache_hit=True,
            )

        order = self._repository.get_by_tracking_code(tracking_code)
        if order is None:
            raise OrderNotFoundError(f"Tracking code '{tracking_code}' not found.")

        snapshot = PublicTrackingSnapshot(
            tracking_code=str(order.tracking_code),
            status=order.status.value,
            city=order.address.city,
            neighborhood=order.address.neighborhood,
            package_description=order.package_description,
            updated_at=order.updated_at.isoformat(),
        )
        self._cache.set(cache_key, json.dumps(asdict(snapshot)), self._ttl_seconds)
        return PublicTrackingResult(snapshot=snapshot, cache_hit=False)
