"""Output port for probing external backing services (Oracle, Redis, etc.)."""

from typing import Protocol

from app.domain.entities.health import DependencyHealth


class ServiceProbeOutputPort(Protocol):
    """Contract implemented by infrastructure probes."""

    def check(self) -> list[DependencyHealth]:
        """Return health snapshots for configured backing dependencies."""
        ...
