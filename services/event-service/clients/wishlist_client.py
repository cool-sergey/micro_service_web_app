import httpx
from config import settings
from fastapi import HTTPException, status

class WishlistServiceUnavailable(Exception):
    pass

async def get_primary_wishlist(user_id: str) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{settings.WISHLIST_SERVICE_URL}/internal/wishlist/primary/{user_id}")
    except httpx.RequestError as e:
        raise WishlistServiceUnavailable() from e

    if r.status_code == 404:
        return None
    if r.status_code != 200:
        raise WishlistServiceUnavailable(f"wishlist-service: {r.status_code}")

    data = r.json()
    return data if isinstance(data, dict) and data.get("id") else None

async def wishlist_belongs_to(wishlist_id: int, user_id: int) -> bool:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(
                f"{settings.WISHLIST_SERVICE_URL}/internal/wishlist/{wishlist_id}/belongs_to/{user_id}"
            )
    except httpx.RequestError as e:
        raise WishlistServiceUnavailable() from e

    if r.status_code == 404:
        return False 
    if r.status_code != 200:
        raise WishlistServiceUnavailable(f"wishlist-service: {r.status_code}")
    return r.json()["belongs"]

async def _resolve_wishlist_id(
    user_id: int,
    requested_wishlist_id: int | None,
) -> int | None:
    if requested_wishlist_id and requested_wishlist_id > 0:
        try:
            belongs = await wishlist_belongs_to(requested_wishlist_id, user_id)
        except WishlistServiceUnavailable:
            raise WishlistServiceUnavailable

        if not belongs:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail='Указанный вишлист вам не принадлежит'
            )
        return requested_wishlist_id
    try:
        primary = await get_primary_wishlist(user_id)
    except WishlistServiceUnavailable:
        raise HTTPException(503, "Сервис списков желаний не отвечает")

    return primary["id"] if primary else None
