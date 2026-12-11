import asyncio
import logging
from app.agents.planner import create_plan
from app.agents.specialists import build_specialists, run_specialist
from app.infrastructure.booking_gateway import MockBookingGateway
from app.schemas import BookingRequest, BookingResponse, TaskResult

logger = logging.getLogger(__name__)


class BookingOrchestrator:
    def __init__(self, gateway: MockBookingGateway | None = None) -> None:
        self.gateway = gateway or MockBookingGateway()
        self.specialists = build_specialists(self.gateway)

    async def handle(self, request: BookingRequest) -> BookingResponse:
        plan = await create_plan(request.message)
        if not plan.tasks:
            return BookingResponse(
                request_id=request.request_id, status="needs_information",
                results=[], summary=plan.user_message
            )

        # Independent domain tasks fan out concurrently; gather preserves input order.
        calls = [
            run_specialist(
                self.specialists[task.kind], task, request.request_id, self.gateway
            )
            for task in plan.tasks
        ]
        raw_results = await asyncio.gather(*calls, return_exceptions=True)

        results: list[TaskResult] = []
        for task, value in zip(plan.tasks, raw_results, strict=True):
            if isinstance(value, BaseException):
                logger.error(
                    "Specialist failed for task_id=%s",
                    task.task_id,
                    exc_info=(type(value), value, value.__traceback__),
                )
                results.append(TaskResult(
                    task_id=task.task_id, kind=task.kind, status="failed",
                    message="This booking could not be completed due to an internal error."
                ))
            else:
                results.append(value)

        statuses = {item.status for item in results}
        if statuses == {"confirmed"}:
            status = "completed"
        elif "confirmed" in statuses:
            status = "partially_completed"
        elif "needs_information" in statuses:
            status = "needs_information"
        else:
            status = "failed"

        summary = "; ".join(
            f"{item.kind}: {item.message}" for item in results
        )
        return BookingResponse(
            request_id=request.request_id, status=status,
            results=results, summary=summary
        )
