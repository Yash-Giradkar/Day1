import logging
from fastapi import FastAPI, HTTPException
from app.config import settings
from app.orchestration import BookingOrchestrator
from app.schemas import BookingRequest, BookingResponse

logging.basicConfig(level=settings.log_level)
app = FastAPI(
    title="Multi-Domain Booking Agent",
    version="1.0.0",
    description="Concurrent flower-shop and doctor appointment booking demo."
)
orchestrator = BookingOrchestrator()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/booking-requests", response_model=BookingResponse)
async def create_booking_request(payload: BookingRequest) -> BookingResponse:
    try:
        return await orchestrator.handle(payload)
    except Exception as exc:
        logging.exception("Booking orchestration failed")
        raise HTTPException(
            status_code=500,
            detail="The booking request could not be processed."
        ) from exc


@app.get("/v1/demo-bookings")
async def list_demo_bookings():
    return await orchestrator.gateway.list_bookings()
