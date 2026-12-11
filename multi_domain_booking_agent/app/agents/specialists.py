import json
from agents import Agent, Runner, function_tool
from app.config import settings
from app.infrastructure.booking_gateway import MockBookingGateway
from app.schemas import BookingTask, TaskResult


def build_specialists(gateway: MockBookingGateway):
    @function_tool
    async def create_flower_order(
        idempotency_key: str,
        item: str,
        quantity: int,
        delivery_date: str,
        delivery_time: str,
        customer_name: str,
    ) -> str:
        """Create a flower order after all required order details are available."""
        result = await gateway.book_flower(
            idempotency_key=idempotency_key, item=item, quantity=quantity,
            delivery_date=delivery_date, delivery_time=delivery_time,
            customer_name=customer_name
        )
        return json.dumps({
            "status": result.status, "booking_id": result.booking_id,
            "message": result.message, "details": result.details
        })

    @function_tool
    async def create_doctor_appointment(
        idempotency_key: str,
        specialty: str,
        appointment_date: str,
        appointment_time: str,
        patient_name: str,
    ) -> str:
        """Book a clinic appointment when specialty, date, time and patient name are known."""
        result = await gateway.book_doctor(
            idempotency_key=idempotency_key, specialty=specialty,
            appointment_date=appointment_date, appointment_time=appointment_time,
            patient_name=patient_name
        )
        return json.dumps({
            "status": result.status, "booking_id": result.booking_id,
            "message": result.message, "details": result.details
        })

    flower_agent = Agent(
        name="Flower Shop Booking Specialist",
        instructions="""
You handle flower-shop orders only. Read the task JSON.
Required: item, quantity (integer), delivery_date, delivery_time, customer_name.
If any required field is missing or ambiguous, do NOT call the booking tool.
Ask only for missing information and return status needs_information.
Never invent inventory or claim a booking without a successful tool result.
Use the task_id and request_id to form the supplied idempotency_key.
If all details exist, call create_flower_order exactly once and report its result.
""",
        model=settings.openai_model,
        tools=[create_flower_order],
    )

    doctor_agent = Agent(
        name="Doctor Appointment Specialist",
        instructions="""
You handle doctor appointments only. Read the task JSON.
Required: specialty, appointment_date, appointment_time, patient_name.
If any required field is missing or ambiguous, do NOT call the booking tool.
Ask only for missing information and return status needs_information.
Never provide diagnosis or medical advice. Never invent a clinician, slot, or confirmation.
Use the task_id and request_id to form the supplied idempotency_key.
If all details exist, call create_doctor_appointment exactly once and report its result.
""",
        model=settings.openai_model,
        tools=[create_doctor_appointment],
    )
    return {"flower": flower_agent, "doctor": doctor_agent}


async def run_specialist(
    agent: Agent, task: BookingTask, request_id: str, gateway: MockBookingGateway
) -> TaskResult:
    task_input = {
        "request_id": request_id,
        "task_id": task.task_id,
        "idempotency_key": f"{request_id}:{task.task_id}",
        "description": task.description,
        "payload": task.payload,
    }
    result = await Runner.run(agent, json.dumps(task_input, ensure_ascii=False))
    text = str(result.final_output or "")

    # Confirmation is read from the provider adapter, never inferred from model prose.
    provider_result = await gateway.get_result(task_input["idempotency_key"])
    if provider_result is not None:
        mapped = (
            provider_result.status
            if provider_result.status in {"confirmed", "unavailable", "failed"}
            else "failed"
        )
        return TaskResult(
            task_id=task.task_id, kind=task.kind, status=mapped,
            message=provider_result.message,
            booking_id=provider_result.booking_id,
            details=provider_result.details,
        )

    lowered = text.lower()
    if "needs_information" in lowered or "missing" in lowered or "please provide" in lowered:
        return TaskResult(
            task_id=task.task_id, kind=task.kind, status="needs_information",
            message=text
        )
    return TaskResult(
        task_id=task.task_id, kind=task.kind, status="failed",
        message=text or "The specialist did not return a booking result."
    )


def _extract_tool_result(text: str) -> dict | None:
    # Specialists are instructed to return the tool's JSON result verbatim.
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) and "status" in value else None
    except (json.JSONDecodeError, TypeError):
        return None
