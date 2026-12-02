"""Lightweight TCP/in-memory probe adapter for local and CI execution."""

import socket

from app.domain.entities.health import DependencyHealth, ServiceStatus


class StaticServiceProbe:
    """In-memory probe used in unit tests and offline mode."""

    def __init__(self, dependencies: list[DependencyHealth] | None = None) -> None:
        self._dependencies = dependencies or [
            DependencyHealth(name="oracle-xe", status=ServiceStatus.HEALTHY, detail="in-memory"),
            DependencyHealth(name="redis", status=ServiceStatus.HEALTHY, detail="in-memory"),
        ]

    def check(self) -> list[DependencyHealth]:
        return list(self._dependencies)


class TcpServiceProbe:
    """Checks TCP reachability of configured Oracle XE and Redis services."""

    def __init__(
        self,
        oracle_host: str,
        oracle_port: int,
        redis_host: str,
        redis_port: int,
        timeout_seconds: float = 0.5,
    ) -> None:
        self._targets = [
            ("oracle-xe", oracle_host, oracle_port),
            ("redis", redis_host, redis_port),
        ]
        self._timeout = timeout_seconds

    def check(self) -> list[DependencyHealth]:
        results: list[DependencyHealth] = []
        for name, host, port in self._targets:
            try:
                with socket.create_connection((host, port), timeout=self._timeout):
                    results.append(
                        DependencyHealth(
                            name=name,
                            status=ServiceStatus.HEALTHY,
                            detail=f"reachable at {host}:{port}",
                        )
                    )
            except OSError:
                results.append(
                    DependencyHealth(
                        name=name,
                        status=ServiceStatus.DEGRADED,
                        detail=f"unreachable at {host}:{port}",
                    )
                )
        return results
