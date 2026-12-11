import argparse
import asyncio
import json
import uuid
from app.orchestration import BookingOrchestrator
from app.schemas import BookingRequest


async def main() -> None:
    parser = argparse.ArgumentParser(description="Run the booking agent from a terminal.")
    parser.add_argument("message", help="Natural-language booking request")
    args = parser.parse_args()
    request = BookingRequest(
        request_id=str(uuid.uuid4()), user_id="demo-user", message=args.message
    )
    response = await BookingOrchestrator().handle(request)
    print(json.dumps(response.model_dump(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
