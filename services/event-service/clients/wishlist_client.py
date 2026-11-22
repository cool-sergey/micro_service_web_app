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

async def wishlist_belongs_to(wishlist_id: int, user_id: int) -> bool:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(
                f"{settings.WISHLIST_SERVICE_URL}/wishlist/{wishlist_id}/belongs_to/{user_id}"
            )
    except httpx.RequestError as e:
        raise WishlistServiceUnavailable() from e

    if r.status_code != 200:
        raise WishlistServiceUnavailable(f"wishlist-service: {r.status_code}")
    return r.json()["belongs"]

async def _resolve_wishlist_id(
    user_id: int,
    requested_wishlist_id: int | None,
) -> int | None:
    if requested_wishlist_id is not None:
        try:
            belongs = await wishlist_belongs_to(requested_wishlist_id, user_id)
        except WishlistServiceUnavailable:
            raise HTTPException(503, "Сервис списков желаний не отвечает")

        if not belongs:
            raise HTTPException(
                403, "Указанный вишлист вам не принадлежит"
            )
        return requested_wishlist_id
    try:
        primary = await get_primary_wishlist(user_id)
    except WishlistServiceUnavailable:
        raise HTTPException(503, "Сервис списков желаний не отвечает")

    return primary["id"] if primary else None
