import httpx
from config import settings


class EventsServiceUnavailable(Exception):
    pass


class PairNotFound(Exception):
    pass


async def get_pair_of(event_id: str, user_id: int) -> dict:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(
                f"{settings.EVENT_SERVICE_URL}/internal/events/{event_id}/pairs_of/{user_id}"
            )
    except httpx.RequestError as e:
        raise EventsServiceUnavailable() from e

    if r.status_code == 404:
        raise PairNotFound()
    if r.status_code != 200:
        raise EventsServiceUnavailable(f"events-service: {r.status_code}")
    return r.json()


async def is_active(event_id: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(
                f"{settings.EVENTS_SERVICE_URL}/internal/events/{event_id}/is_active"
            )
    except httpx.RequestError as e:
        raise EventsServiceUnavailable() from e

    if r.status_code == 404:
        return False
    if r.status_code != 200:
        raise EventsServiceUnavailable(f"events-service: {r.status_code}")
    return r.json()["active"]
