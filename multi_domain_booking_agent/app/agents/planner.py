from agents import Agent, Runner
from app.config import settings
from app.schemas import BookingPlan


PLANNER_INSTRUCTIONS = """
You are the intent-planning component for a booking assistant.
Extract EVERY independent booking requested by the user.
Supported domains:
- flower: flower shop orders / bouquets / floral products
- doctor: doctor, clinic, specialist, or medical appointment booking

Return a BookingPlan. Put user-provided facts in payload; never invent missing values.
Flower payload keys: item, quantity, delivery_date, delivery_time, customer_name.
Doctor payload keys: specialty, appointment_date, appointment_time, patient_name.
Preserve dates and times as the user stated them. Do not silently assume a year,
timezone, clinic, price, or availability. If the user asks for an unsupported domain,
do not misclassify it as a supported booking. Split compound requests into separate tasks.
The downstream specialist will ask for missing required information.
"""


planner_agent = Agent(
    name="Booking Intent Planner",
    instructions=PLANNER_INSTRUCTIONS,
    model=settings.openai_model,
    output_type=BookingPlan,
)


async def create_plan(message: str) -> BookingPlan:
    result = await Runner.run(planner_agent, message)
    if not isinstance(result.final_output, BookingPlan):
        raise RuntimeError("Planner did not return a valid BookingPlan.")
    return result.final_output
