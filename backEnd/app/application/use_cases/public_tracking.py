"""Cache-Aside use case for public package tracking without login."""

import json
from dataclasses import asdict, dataclass, field

from app.domain.entities.order import PRIVATE_EVENT_TYPES
from app.domain.exceptions import OrderNotFoundError
from app.domain.value_objects.tracking_code import TrackingCode
from app.ports.output.cache_port import CachePort
from app.ports.output.order_repository import OrderRepositoryPort
from app.ports.output.tenant_repository import TenantRepositoryPort

# Bump the version whenever PublicTrackingSnapshot changes shape, so payloads cached by an
# older release are ignored instead of failing to deserialize.
_CACHE_KEY_VERSION = "v2"


def tracking_cache_key(tracking_code: str) -> str:
    return f"track:{_CACHE_KEY_VERSION}:{tracking_code}"


@dataclass(frozen=True, slots=True)
class PublicTrackingEvent:
    event_type: str
    occurred_at: str


@dataclass(frozen=True, slots=True)
class PublicTrackingSnapshot:
    """Sanitized public shipment state (no phone numbers, people or internal ids)."""

    tracking_code: str
    status: str
    city: str
    neighborhood: str
    package_description: str
    updated_at: str
    business_name: str = ""
    created_at: str = ""
    events: list[PublicTrackingEvent] = field(default_factory=list)

    @classmethod
    def from_json(cls, raw: str) -> "PublicTrackingSnapshot":
        data = json.loads(raw)
        data["events"] = [PublicTrackingEvent(**event) for event in data.get("events", [])]
        return cls(**data)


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
        tenants: TenantRepositoryPort | None = None,
    ) -> None:
        self._repository = repository
        self._cache = cache
        self._ttl_seconds = ttl_seconds
        self._tenants = tenants

    def execute(self, raw_tracking_code: str) -> PublicTrackingResult:
        tracking_code = TrackingCode(raw_tracking_code)
        cache_key = tracking_cache_key(str(tracking_code))

        cached = self._cache.get(cache_key)
        if cached is not None:
            try:
                snapshot = PublicTrackingSnapshot.from_json(cached)
            except (TypeError, ValueError, KeyError):
                self._cache.delete(cache_key)  # corrupt or foreign payload: treat as a miss
            else:
                return PublicTrackingResult(snapshot=snapshot, cache_hit=True)

        order = self._repository.get_by_tracking_code(tracking_code)
        if order is None:
            raise OrderNotFoundError(f"Tracking code '{tracking_code}' not found.")

        business_name = str(order.tenant_id)
        if self._tenants is not None:
            tenant = self._tenants.get(order.tenant_id)
            if tenant is not None:
                business_name = tenant.business_name

        snapshot = PublicTrackingSnapshot(
            tracking_code=str(order.tracking_code),
            status=order.status.value,
            city=order.address.city,
            neighborhood=order.address.neighborhood,
            package_description=order.package_description,
            updated_at=order.updated_at.isoformat(),
            business_name=business_name,
            created_at=order.created_at.isoformat(),
            events=[
                PublicTrackingEvent(
                    event_type=event.event_type.value,
                    occurred_at=event.occurred_at.isoformat(),
                )
                for event in sorted(order.events, key=lambda e: e.occurred_at)
                if event.event_type not in PRIVATE_EVENT_TYPES
            ],
        )
        self._cache.set(cache_key, json.dumps(asdict(snapshot)), self._ttl_seconds)
        return PublicTrackingResult(snapshot=snapshot, cache_hit=False)
