"""Input port for system health checks."""

from typing import Protocol

from app.domain.entities.health import SystemHealth


class HealthCheckInputPort(Protocol):
    """Contract exposed by the application layer to query service health."""

    def execute(self) -> SystemHealth:
        """Evaluate current application and dependency health."""
        ...
