from typing import Any, Literal
from pydantic import BaseModel, Field


BookingKind = Literal["flower", "doctor"]


class BookingTask(BaseModel):
    task_id: str = Field(description="Stable identifier within this request, e.g. task-1")
    kind: BookingKind
    description: str
    payload: dict[str, Any] = Field(default_factory=dict)


class BookingPlan(BaseModel):
    tasks: list[BookingTask] = Field(default_factory=list)
    user_message: str = Field(
        default="I could not identify a booking request. Please describe what you want to book."
    )


class BookingRequest(BaseModel):
    request_id: str = Field(min_length=8, max_length=128)
    user_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=3, max_length=8000)


class TaskResult(BaseModel):
    task_id: str
    kind: BookingKind
    status: Literal["confirmed", "needs_information", "unavailable", "failed"]
    message: str
    booking_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class BookingResponse(BaseModel):
    request_id: str
    status: Literal["completed", "partially_completed", "needs_information", "failed"]
    results: list[TaskResult]
    summary: str
