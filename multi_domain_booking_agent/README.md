# Multi-Domain Booking Agent (Python)

A modular reference implementation of a multi-use-case booking assistant using the
**OpenAI Agents SDK**. It supports two domains in this starter: flower-shop orders and
doctor appointments. The planner extracts independent tasks; specialist agents validate
domain requirements and invoke typed tools; the orchestrator runs independent tasks
concurrently with `asyncio.gather`.

> **Important:** This repository is a runnable integration demo, not a live booking
> integration. `MockBookingGateway` simulates a flower shop and clinic. It does not contact
> a real retailer, clinic, doctor, calendar, payment processor, or patient-record system.
> Replace it with provider adapters and real credentials before production use. Demo
> bookings are stored in memory and disappear when the process restarts.

## Capabilities

- Compound request decomposition into independent flower and doctor tasks.
- Dedicated OpenAI Agents SDK specialist agents.
- Concurrent specialist execution and consolidated results.
- Required-field checks delegated to specialist instructions.
- Deterministic mock availability outcomes.
- Idempotency key per request/task to prevent duplicate mock bookings.
- Partial-success reporting (one booking may succeed while another fails).
- FastAPI endpoint, CLI, health endpoint, tests, Dockerfile, and environment configuration.

## Quick start

Requires Python 3.11+ and an OpenAI API key.

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1

pip install -e ".[dev]"
cp .env.example .env
# Set OPENAI_API_KEY in .env
```

Run the API:

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for Swagger UI.

Example request:

```bash
curl -X POST http://127.0.0.1:8000/v1/booking-requests \
  -H "Content-Type: application/json" \
  -d '{
    "request_id": "demo-request-0001",
    "user_id": "user-42",
    "message": "Order 20 red roses for delivery on 2026-12-12 at 5 PM for Asha, and book a cardiologist appointment on 2026-12-12 at 6 PM for Asha."
  }'
```

The demo gateway confirms ordinary items and times. It deliberately returns an unavailable
result for a flower item containing `unavailable` and for doctor times beginning `00:`.
These deterministic cases make failure handling easy to demonstrate.

Run from CLI:

```bash
python -m app.cli "Order 12 tulips on 2026-12-12 at 16:00 for Asha and book a dermatologist on 2026-12-12 at 17:00 for Asha"
```

Run tests:

```bash
pytest -q
```

## Architecture

```text
Client
  |
  v
FastAPI / CLI
  |
  v
BookingOrchestrator
  |
  +--> Booking Intent Planner (Agents SDK, structured BookingPlan)
  |       |
  |       +--> flower task
  |       +--> doctor task
  |
  +--> asyncio.gather (parallel fan-out)
          |
          +--> Flower Shop Specialist Agent --> create_flower_order tool
          |                                      |
          |                                      v
          |                               Flower provider adapter
          |
          +--> Doctor Appointment Specialist --> create_doctor_appointment tool
                                                 |
                                                 v
                                          Clinic provider adapter
          |
          v
     Result aggregation --> completed / partially_completed / needs_information / failed
```

### Why this architecture?

1. **Planner separated from execution:** the LLM extracts intent and facts; business services
   own booking side effects. A model should not invent a booking or decide that an API succeeded.
2. **Specialists are bounded:** flower and doctor agents have different instructions and tools.
   This limits accidental cross-domain tool use and makes permissions easier to reason about.
3. **Parallel fan-out/fan-in:** bookings are independent, so `asyncio.gather` reduces wall-clock
   latency versus waiting for one booking before starting the other.
4. **Partial success is explicit:** if the flower order succeeds and the clinic is unavailable,
   the result is `partially_completed`; the system does not pretend the whole request failed.
5. **Provider boundary:** the gateway is the seam where real retailer and clinic APIs belong.
   The agent layer should not contain vendor-specific HTTP code.

## Request workflow

1. API validates request envelope and size.
2. Planner agent produces a Pydantic `BookingPlan` with one task per requested booking.
3. Orchestrator dispatches tasks to the matching specialist concurrently.
4. Each specialist checks required fields. Missing data results in `needs_information` and
   the booking tool must not be called.
5. If complete, the specialist calls its domain-specific function tool.
6. Provider adapter checks availability and creates a booking using an idempotency key.
7. Orchestrator isolates task failures, aggregates outcomes, and returns one response.

## Example response shape

```json
{
  "request_id": "demo-request-0001",
  "status": "completed",
  "results": [
    {
      "task_id": "task-1",
      "kind": "flower",
      "status": "confirmed",
      "message": "Flower order confirmed for 20 x red roses.",
      "booking_id": "DEMO-...",
      "details": {"provider": "Mock Flower Shop"}
    },
    {
      "task_id": "task-2",
      "kind": "doctor",
      "status": "confirmed",
      "message": "cardiologist appointment confirmed.",
      "booking_id": "DEMO-...",
      "details": {"provider": "Mock Clinic"}
    }
  ],
  "summary": "flower: ...; doctor: ..."
}
```

## Enterprise hardening checklist

This sample demonstrates separation of concerns, typed contracts, bounded specialist
responsibilities, concurrency, idempotency at the adapter boundary, and partial-failure
isolation. It is **not production-ready without** the controls below:

### Persistence and distributed idempotency
- Replace the in-memory gateway with PostgreSQL-backed booking and request tables.
- Add unique constraints on `(provider, idempotency_key)` and persist provider responses.
- Persist workflow/task states (`received`, `planned`, `awaiting_input`, `booking`,
  `confirmed`, `failed`, `compensation_required`).
- Use a transactional outbox for reliable downstream events.
- Use a durable workflow engine/queue for retries and long-running requests.

### Real provider integration
- Implement `FlowerShopPort` and `ClinicPort` interfaces with authenticated adapters.
- Query availability before creating a booking; handle provider-side race conditions.
- Treat provider response as the source of truth. Never infer confirmation from an LLM response.
- Use provider idempotency tokens where supported; otherwise reconcile uncertain outcomes.
- Store provider booking IDs and cancellation references securely.

### Safety, privacy, and compliance
- Require explicit user confirmation before committing purchases or appointments when
  price, cancellation policy, provider, location, or other material terms are not clear.
- Do not collect or expose unnecessary health data. Keep appointment scheduling separate
  from diagnosis and treatment advice.
- Add authentication, authorization, tenant isolation, rate limits, audit logs, encryption,
  retention policies, and secrets management.
- Do not log raw patient details, access tokens, payment details, or full prompts by default.
- Apply input/output validation and prompt-injection defenses. Tool authorization must be
  enforced in code, not only in agent instructions.

### Reliability and operations
- Add per-provider timeouts, bounded retries with exponential backoff and jitter, circuit
  breakers, concurrency limits, and cancellation propagation.
- Distinguish a definitive failure from an unknown outcome after a network timeout.
  For unknown outcomes, query provider status before retrying to avoid duplicate bookings.
- Add OpenTelemetry traces, correlation IDs, metrics, structured logs, alerts, and redaction.
- Add contract tests against provider sandboxes, load tests, chaos tests, and replayable
  evaluation datasets for planner accuracy.
- Add human approval gates for high-value orders or ambiguous medical appointment details.

### Distributed transaction reality
Flower and clinic bookings cannot normally share one ACID transaction. If one succeeds and
the other fails, use a **Saga**: preserve the successful booking, report partial completion,
and optionally request user approval to cancel/compensate it. Do not silently cancel a
successful booking unless the business policy and user authorization permit it.

## Adding another domain

For a new domain such as restaurant, hotel, taxi, or package delivery:

1. Add a task kind and typed payload schema.
2. Implement a provider port and adapter.
3. Add a specialist agent with only the tools it needs.
4. Register the specialist in `build_specialists`.
5. Add planner instructions and tests.
6. Add domain-specific confirmation, cancellation, and compensation rules.

Avoid putting every vendor API into one giant tool or one giant agent.

## OpenAI Agents SDK vs Strands

This implementation uses OpenAI Agents SDK because the requested deliverable is explicitly
based on OpenAI Agents. Its primitives include agents, function tools, handoffs/agent-as-tool
patterns, guardrails, sessions, and tracing. See the official
[OpenAI Agents SDK docs](https://openai.github.io/openai-agents-python/).

Strands Agents is also a valid framework and offers agents-as-tools, graph, and swarm
multi-agent patterns, with support for multiple model providers. For this known workflow,
the deterministic fan-out/fan-in orchestration in Python is intentional: the domains are
known and independent, so an autonomous swarm would add unnecessary routing variability.
See [Strands documentation](https://strandsagents.com/latest/documentation/docs/) and
[Strands multi-agent patterns](https://strandsagents.com/docs/user-guide/sdk/multi-agent/multi-agent-patterns/).

## Important implementation note

The planner and specialist decisions are LLM-driven, so output quality depends on model
availability and prompt quality. The booking gateway remains deterministic. In a production
system, consider making the planner output schema stricter, validating dates/timezones with
domain code, and moving the commit step behind a user approval token. The sample's in-memory
idempotency protects concurrent duplicate tool calls only within one running process; it is
not a substitute for a database uniqueness constraint.
