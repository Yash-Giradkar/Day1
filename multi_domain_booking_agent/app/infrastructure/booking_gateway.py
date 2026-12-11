import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class GatewayResult:
    status: str
    booking_id: str | None
    message: str
    details: dict[str, Any]


class MockBookingGateway:
    """Deterministic local provider simulator.

    Replace this adapter with authenticated clinic/retailer APIs in production.
    The in-memory store is intentionally suitable only for demos and tests.
    """

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._by_idempotency_key: dict[str, GatewayResult] = {}
        self._bookings: list[dict[str, Any]] = []

    @staticmethod
    def _booking_id(key: str) -> str:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:10].upper()
        return f"DEMO-{digest}"

    async def book_flower(
        self, *, idempotency_key: str, item: str, quantity: int,
        delivery_date: str, delivery_time: str, customer_name: str
    ) -> GatewayResult:
        async with self._lock:
            if idempotency_key in self._by_idempotency_key:
                return self._by_idempotency_key[idempotency_key]

            if quantity < 1 or quantity > 500:
                return GatewayResult("failed", None, "Quantity must be between 1 and 500.", {})
            if "unavailable" in item.lower():
                return GatewayResult("unavailable", None, f"{item} is currently unavailable.", {})

            booking_id = self._booking_id(idempotency_key)
            details = {
                "item": item, "quantity": quantity, "delivery_date": delivery_date,
                "delivery_time": delivery_time, "customer_name": customer_name,
                "provider": "Mock Flower Shop"
            }
            result = GatewayResult(
                "confirmed", booking_id,
                f"Flower order confirmed for {quantity} x {item}.", details
            )
            self._bookings.append({"id": booking_id, "kind": "flower", **details})
            self._by_idempotency_key[idempotency_key] = result
            return result

    async def book_doctor(
        self, *, idempotency_key: str, specialty: str, appointment_date: str,
        appointment_time: str, patient_name: str
    ) -> GatewayResult:
        async with self._lock:
            if idempotency_key in self._by_idempotency_key:
                return self._by_idempotency_key[idempotency_key]

            if appointment_time.startswith("00:"):
                return GatewayResult("unavailable", None, "That appointment slot is unavailable.", {})
            booking_id = self._booking_id(idempotency_key)
            details = {
                "specialty": specialty, "appointment_date": appointment_date,
                "appointment_time": appointment_time, "patient_name": patient_name,
                "provider": "Mock Clinic"
            }
            result = GatewayResult(
                "confirmed", booking_id,
                f"{specialty} appointment confirmed.", details
            )
            self._bookings.append({"id": booking_id, "kind": "doctor", **details})
            self._by_idempotency_key[idempotency_key] = result
            return result

    async def get_result(self, idempotency_key: str) -> GatewayResult | None:
        async with self._lock:
            return self._by_idempotency_key.get(idempotency_key)

    async def list_bookings(self) -> list[dict[str, Any]]:
        async with self._lock:
            return list(self._bookings)
