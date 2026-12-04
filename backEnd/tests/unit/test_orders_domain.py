"""Unit tests for Order aggregate and state machine invariants (US-04)."""

import pytest

from app.domain.entities.order import Address, Order, OrderStatus, Recipient
from app.domain.exceptions import InvalidStateTransitionError
from app.domain.value_objects.tenant_id import TenantId


def _sample_order() -> Order:
    return Order(
        tenant_id=TenantId("tienda-cali-01"),
        recipient=Recipient(full_name="Ana Gómez", phone="3105551234", email="ANA@TEST.COM"),
        address=Address(street="Cra 5 # 12-34", city="Cali", neighborhood="San Antonio"),
        package_description="Zapatos deportivos talla 40",
        weight_kg=1.2,
    )


def test_order_initializes_with_created_status_and_valid_tracking_code() -> None:
    order = _sample_order()
    assert order.status == OrderStatus.CREATED
    assert str(order.tracking_code).startswith("DF-")
    assert order.recipient.email == "ana@test.com"


def test_order_valid_lifecycle_transitions() -> None:
    order = _sample_order()
    order.transition_to(OrderStatus.IN_TRANSIT)
    assert order.status == OrderStatus.IN_TRANSIT

    order.transition_to(OrderStatus.DELIVERED)
    assert order.status == OrderStatus.DELIVERED


def test_order_rejects_illegal_state_transitions() -> None:
    order = _sample_order()
    with pytest.raises(InvalidStateTransitionError):
        order.transition_to(OrderStatus.DELIVERED)

    order.transition_to(OrderStatus.CANCELLED)
    with pytest.raises(InvalidStateTransitionError):
        order.transition_to(OrderStatus.IN_TRANSIT)


def test_domain_value_validations() -> None:
    with pytest.raises(ValueError, match="full_name"):
        Recipient(full_name="A", phone="3105551234")
    with pytest.raises(ValueError, match="phone"):
        Recipient(full_name="Ana", phone="123")
    with pytest.raises(ValueError, match="street"):
        Address(street="Cll", city="Cali")
    with pytest.raises(ValueError, match="city"):
        Address(street="Calle 10 # 20-30", city="C")
    with pytest.raises(ValueError, match="weight_kg"):
        Order(
            tenant_id=TenantId("tienda-cali-01"),
            recipient=Recipient(full_name="Ana Gómez", phone="3105551234"),
            address=Address(street="Cra 5 # 12-34", city="Cali"),
            package_description="Caja mediana",
            weight_kg=0,
        )
