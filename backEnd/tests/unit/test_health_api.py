"""API adapter tests for health endpoints."""

from fastapi.testclient import TestClient

from app.adapters.persistence.memory_probe import StaticServiceProbe, TcpServiceProbe
from app.config import Settings
from app.domain.entities.health import DependencyHealth, ServiceStatus
from app.main import create_app


def test_health_endpoints_return_healthy_snapshot() -> None:
    app = create_app(
        settings=Settings(app_env="test"),
        service_probe=StaticServiceProbe(),
    )
    client = TestClient(app)

    for path in ("/health", "/api/v1/health"):
        response = client.get(path)
        assert response.status_code == 200
        body = response.json()
        assert body["service"] == "DropFlow API"
        assert body["status"] == "healthy"
        assert len(body["dependencies"]) == 2


def test_health_endpoint_reports_degraded_dependency() -> None:
    probe = StaticServiceProbe(
        dependencies=[
            DependencyHealth(name="oracle-xe", status=ServiceStatus.HEALTHY, detail="ok"),
            DependencyHealth(name="redis", status=ServiceStatus.DEGRADED, detail="offline"),
        ]
    )
    app = create_app(settings=Settings(app_env="test"), service_probe=probe)
    client = TestClient(app)

    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "degraded"


def test_tcp_probe_handles_unreachable_targets_gracefully() -> None:
    probe = TcpServiceProbe(
        oracle_host="127.0.0.1",
        oracle_port=1,
        redis_host="127.0.0.1",
        redis_port=1,
        timeout_seconds=0.05,
    )
    results = probe.check()
    assert len(results) == 2
    assert all(dep.status == ServiceStatus.DEGRADED for dep in results)
