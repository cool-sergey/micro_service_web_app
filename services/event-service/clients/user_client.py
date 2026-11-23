import httpx
from config import settings

class UsersServiceUnavailable(Exception):
    pass

class UserNotFound(Exception):
    pass

async def get_user(user_id: int) -> dict:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{settings.USERS_SERVICE_URL}/internal/users/{user_id}")
    except httpx.RequestError as e:
        raise UsersServiceUnavailable() from e

    if r.status_code == 404:
        raise UserNotFound()
    if r.status_code != 200:
        raise UsersServiceUnavailable(f"users-service: {r.status_code}")
    return r.json()
