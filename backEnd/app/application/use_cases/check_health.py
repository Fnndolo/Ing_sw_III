"""Health check use case implementation."""

from app.domain.entities.health import SystemHealth
from app.ports.output.service_probe import ServiceProbeOutputPort


class CheckHealthUseCase:
    """Use case that aggregates runtime metadata with backing service probes."""

    def __init__(
        self,
        service_name: str,
        version: str,
        environment: str,
        probe: ServiceProbeOutputPort,
    ) -> None:
        self._service_name = service_name
        self._version = version
        self._environment = environment
        self._probe = probe

    def execute(self) -> SystemHealth:
        """Collect dependency status and construct an immutable health snapshot."""
        dependencies = tuple(self._probe.check())
        return SystemHealth(
            service=self._service_name,
            version=self._version,
            environment=self._environment,
            dependencies=dependencies,
        )
