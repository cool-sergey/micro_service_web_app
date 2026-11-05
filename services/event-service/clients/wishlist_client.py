import httpx
from config import settings

class WishlistServiceUnavailable(Exception):
    pass

async def get_primary_wishlist(user_id: str) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{settings.WISHLIST_SERVICE_URL}/wishlist/primary/{user_id}")
    except httpx.RequestError as e:
        raise WishlistServiceUnavailable() from e

    if r.status_code == 404:
        raise WishlistServiceUnavailable(f"wishlist-service: {r.status_code}")
    if r.status_code != 200:
        raise WishlistServiceUnavailable(f"wishlist-service: {r.status_code}")

    data = r.json()
    return data if isinstance(data, dict) and data.get("user_id") else None
