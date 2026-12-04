"""System health domain entities."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class ServiceStatus(StrEnum):
    """Operational state for an individual dependency or the overall service."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass(frozen=True, slots=True)
class DependencyHealth:
    """Health report for a backing infrastructure component."""

    name: str
    status: ServiceStatus
    detail: str = ""


@dataclass(frozen=True, slots=True)
class SystemHealth:
    """Aggregated health snapshot of the DropFlow API."""

    service: str
    version: str
    environment: str
    dependencies: tuple[DependencyHealth, ...] = field(default_factory=tuple)
    checked_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def status(self) -> ServiceStatus:
        """Compute aggregate status from backing dependencies."""
        if any(dep.status == ServiceStatus.UNHEALTHY for dep in self.dependencies):
            return ServiceStatus.UNHEALTHY
        if any(dep.status == ServiceStatus.DEGRADED for dep in self.dependencies):
            return ServiceStatus.DEGRADED
        return ServiceStatus.HEALTHY
