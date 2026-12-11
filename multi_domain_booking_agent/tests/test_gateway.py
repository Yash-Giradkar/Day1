import asyncio
import pytest
from app.infrastructure.booking_gateway import MockBookingGateway


@pytest.mark.asyncio
async def test_idempotency_returns_same_booking():
    gateway = MockBookingGateway()
    kwargs = dict(
        idempotency_key="request-123:task-1", item="red roses", quantity=20,
        delivery_date="2026-12-12", delivery_time="17:00", customer_name="Asha"
    )
    first, second = await asyncio.gather(
        gateway.book_flower(**kwargs), gateway.book_flower(**kwargs)
    )
    assert first.booking_id == second.booking_id
    assert len(await gateway.list_bookings()) == 1


@pytest.mark.asyncio
async def test_unavailable_flower_does_not_create_booking():
    gateway = MockBookingGateway()
    result = await gateway.book_flower(
        idempotency_key="x", item="unavailable orchid", quantity=1,
        delivery_date="2026-12-12", delivery_time="17:00", customer_name="Asha"
    )
    assert result.status == "unavailable"
    assert await gateway.list_bookings() == []
