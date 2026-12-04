"""Tests verifying Prometheus RED metrics endpoint (US-15)."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_prometheus_metrics_endpoint_exposes_http_metrics() -> None:
    client = TestClient(create_app(settings=Settings(app_env="test")))
    assert client.get("/health").status_code == 200

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "http_requests_total" in metrics.text
    assert "http_request_duration_seconds" in metrics.text
