"""Unit tests for core domain entities and value objects."""

import pytest

from app.domain.entities.health import DependencyHealth, ServiceStatus, SystemHealth
from app.domain.value_objects.tenant_id import TenantId
from app.domain.value_objects.tracking_code import TrackingCode


def test_tenant_id_normalizes_valid_value() -> None:
    tenant = TenantId("  Tienda_Cali-01 ")
    assert tenant.value == "tienda_cali-01"
    assert str(tenant) == "tienda_cali-01"


@pytest.mark.parametrize("raw", ["", "ab", "UPPER SPACE", "../etc", "tenant;DROP"])
def test_tenant_id_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(ValueError, match="TenantId"):
        TenantId(raw)


def test_tracking_code_generate_produces_valid_code() -> None:
    code = TrackingCode.generate()
    assert str(code).startswith("DF-")
    assert len(str(code)) == 11


def test_tracking_code_rejects_invalid_format() -> None:
    with pytest.raises(ValueError, match="TrackingCode"):
        TrackingCode("INVALID-123")


def test_system_health_status_aggregation() -> None:
    healthy = SystemHealth(
        service="DropFlow API",
        version="0.1.0",
        environment="test",
        dependencies=(DependencyHealth("redis", ServiceStatus.HEALTHY),),
    )
    assert healthy.status == ServiceStatus.HEALTHY

    degraded = SystemHealth(
        service="DropFlow API",
        version="0.1.0",
        environment="test",
        dependencies=(
            DependencyHealth("oracle-xe", ServiceStatus.HEALTHY),
            DependencyHealth("redis", ServiceStatus.DEGRADED),
        ),
    )
    assert degraded.status == ServiceStatus.DEGRADED

    unhealthy = SystemHealth(
        service="DropFlow API",
        version="0.1.0",
        environment="test",
        dependencies=(
            DependencyHealth("oracle-xe", ServiceStatus.UNHEALTHY),
            DependencyHealth("redis", ServiceStatus.DEGRADED),
        ),
    )
    assert unhealthy.status == ServiceStatus.UNHEALTHY
