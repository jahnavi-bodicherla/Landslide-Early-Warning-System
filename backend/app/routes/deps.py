from fastapi import HTTPException
from ..core.platform import platform


def require_ready() -> None:
    """A starting platform is not a missing one: say 503, not 404."""
    if not platform.ready:
        raise HTTPException(status_code=503, detail="Platform is still starting. Retry in a moment.",
                            headers={"Retry-After": "2"})


def zone_or_404(zone_id: str) -> dict:
    require_ready()
    z = platform.zones.get(zone_id)
    if not z:
        raise HTTPException(status_code=404, detail=f"No monitoring zone with id '{zone_id}'")
    return z


def found(obj, what: str):
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{what} not found")
    return obj
