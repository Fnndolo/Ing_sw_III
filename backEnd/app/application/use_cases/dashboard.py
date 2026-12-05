"""Merchant dashboard metrics computed from a lightweight projection of the orders."""

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone

from app.application.actor import Actor, require_admin
from app.domain.entities.auth import UserRole
from app.domain.entities.order import OrderStatus
from app.domain.value_objects.tenant_id import TenantId
from app.ports.output.order_repository import OrderRepositoryPort, OrderStatsRow
from app.ports.output.user_repository import UserRepositoryPort

DAILY_WINDOW_DAYS = 14
TOP_CITIES = 5
TOP_NEIGHBORHOODS = 6
_OPEN = (OrderStatus.CREATED, OrderStatus.IN_TRANSIT)


def _display(name: str) -> str:
    """Capitalize names typed all in lowercase ("palmira" -> "Palmira")."""
    return name[:1].upper() + name[1:] if name.islower() else name


@dataclass(frozen=True, slots=True)
class StatusTotals:
    all: int
    created: int
    in_transit: int
    delivered: int
    cancelled: int


@dataclass(frozen=True, slots=True)
class TodayTotals:
    created: int
    delivered: int


@dataclass(frozen=True, slots=True)
class DailyPoint:
    date: str
    created: int
    delivered: int


@dataclass(frozen=True, slots=True)
class CityCount:
    city: str
    count: int


@dataclass(frozen=True, slots=True)
class NeighborhoodCount:
    neighborhood: str
    count: int


@dataclass(frozen=True, slots=True)
class CourierStats:
    courier_id: str
    full_name: str
    is_active: bool
    assigned_open: int
    delivered_total: int
    delivered_today: int


@dataclass(frozen=True, slots=True)
class DashboardStats:
    generated_at: datetime
    totals: StatusTotals
    today: TodayTotals
    success_rate: float | None
    avg_delivery_minutes: float | None
    unassigned_open: int
    daily: list[DailyPoint]
    top_cities: list[CityCount]
    top_neighborhoods: list[NeighborhoodCount]
    couriers: list[CourierStats]


class GetDashboardStatsUseCase:
    """KPIs for the merchant console. Calendar days use the business time zone."""

    def __init__(
        self,
        orders: OrderRepositoryPort,
        users: UserRepositoryPort,
        utc_offset_hours: int = -5,  # Colombia (no daylight saving time)
    ) -> None:
        self._orders = orders
        self._users = users
        self._tz = timezone(timedelta(hours=utc_offset_hours))

    def _local_day(self, moment: datetime) -> date:
        return moment.astimezone(self._tz).date()

    def execute(self, actor: Actor, now: datetime | None = None) -> DashboardStats:
        require_admin(actor)
        tenant_id = TenantId(actor.tenant_id)
        now = now or datetime.now(UTC)
        today = self._local_day(now)
        rows = self._orders.stats_rows(tenant_id)

        by_status = Counter(row.status for row in rows)
        delivered_rows = [row for row in rows if row.status == OrderStatus.DELIVERED]
        delivered, cancelled = by_status[OrderStatus.DELIVERED], by_status[OrderStatus.CANCELLED]
        closed = delivered + cancelled

        return DashboardStats(
            generated_at=now,
            totals=StatusTotals(
                all=len(rows),
                created=by_status[OrderStatus.CREATED],
                in_transit=by_status[OrderStatus.IN_TRANSIT],
                delivered=delivered,
                cancelled=cancelled,
            ),
            today=TodayTotals(
                created=sum(1 for row in rows if self._local_day(row.created_at) == today),
                delivered=sum(1 for row in delivered_rows if self._delivered_on(row, today)),
            ),
            success_rate=round(delivered / closed, 4) if closed else None,
            avg_delivery_minutes=self._average_minutes(delivered_rows),
            unassigned_open=sum(
                1 for row in rows if row.status in _OPEN and row.assigned_courier_id is None
            ),
            daily=self._daily_series(rows, delivered_rows, today),
            top_cities=self._top_cities(rows),
            top_neighborhoods=self._top_neighborhoods(rows),
            couriers=self._courier_stats(tenant_id, rows, delivered_rows, today),
        )

    def _delivered_on(self, row: OrderStatsRow, day: date) -> bool:
        return row.delivered_at is not None and self._local_day(row.delivered_at) == day

    @staticmethod
    def _average_minutes(delivered_rows: list[OrderStatsRow]) -> float | None:
        durations = [
            (row.delivered_at - row.created_at).total_seconds() / 60
            for row in delivered_rows
            if row.delivered_at is not None and row.delivered_at >= row.created_at
        ]
        return round(sum(durations) / len(durations), 1) if durations else None

    def _daily_series(
        self,
        rows: list[OrderStatsRow],
        delivered_rows: list[OrderStatsRow],
        today: date,
    ) -> list[DailyPoint]:
        created = Counter(self._local_day(row.created_at) for row in rows)
        delivered = Counter(
            self._local_day(row.delivered_at)
            for row in delivered_rows
            if row.delivered_at is not None
        )
        days = [today - timedelta(days=offset) for offset in range(DAILY_WINDOW_DAYS - 1, -1, -1)]
        return [
            DailyPoint(date=day.isoformat(), created=created[day], delivered=delivered[day])
            for day in days
        ]

    @staticmethod
    def _ranked(values: list[str], limit: int) -> list[tuple[str, int]]:
        """Group case-insensitively; show the most frequent spelling ("Valle del Lili")."""
        spellings: dict[str, Counter[str]] = {}
        for value in values:
            cleaned = " ".join(value.split())
            if cleaned:
                spellings.setdefault(cleaned.casefold(), Counter())[cleaned] += 1
        totals = [
            (_display(variants.most_common(1)[0][0]), sum(variants.values()))
            for variants in spellings.values()
        ]
        return sorted(totals, key=lambda item: (-item[1], item[0].casefold()))[:limit]

    def _top_cities(self, rows: list[OrderStatsRow]) -> list[CityCount]:
        ranked = self._ranked([row.city for row in rows], TOP_CITIES)
        return [CityCount(city=city, count=count) for city, count in ranked]

    def _top_neighborhoods(self, rows: list[OrderStatsRow]) -> list[NeighborhoodCount]:
        ranked = self._ranked([row.neighborhood for row in rows], TOP_NEIGHBORHOODS)
        return [NeighborhoodCount(neighborhood=name, count=count) for name, count in ranked]

    def _courier_stats(
        self,
        tenant_id: TenantId,
        rows: list[OrderStatsRow],
        delivered_rows: list[OrderStatsRow],
        today: date,
    ) -> list[CourierStats]:
        couriers = self._users.list_by_tenant(tenant_id, UserRole.COURIER)
        stats = [
            CourierStats(
                courier_id=courier.id,
                full_name=courier.full_name,
                is_active=courier.is_active,
                assigned_open=sum(
                    1
                    for row in rows
                    if row.status in _OPEN and row.assigned_courier_id == courier.id
                ),
                delivered_total=sum(
                    1 for row in delivered_rows if self._delivered_by(row) == courier.id
                ),
                delivered_today=sum(
                    1
                    for row in delivered_rows
                    if self._delivered_by(row) == courier.id and self._delivered_on(row, today)
                ),
            )
            for courier in couriers
        ]
        return sorted(stats, key=lambda c: (-c.delivered_total, c.full_name))

    @staticmethod
    def _delivered_by(row: OrderStatsRow) -> str | None:
        # Credit the assigned courier; fall back to whoever certified the proof.
        return row.assigned_courier_id or row.delivered_by
