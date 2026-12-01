"""Nominatim (OpenStreetMap) geocoding."""
from __future__ import annotations

import requests
from django.conf import settings
from django.core.cache import cache

from ..domain.models import Place
from ..errors import TripError, UpstreamError

_session = requests.Session()


class PlaceNotFound(TripError):
    status = 422


def search(query: str, limit: int = 5) -> list[Place]:
    q = " ".join(query.split())
    if len(q) < 2:
        return []
    ck = f"geo:{limit}:{q.lower()}"
    hit = cache.get(ck)
    if hit is not None:
        return hit
    try:
        resp = _session.get(
            f"{settings.NOMINATIM_URL}/search",
            params={"q": q, "format": "jsonv2", "limit": limit},
            headers={"User-Agent": settings.HTTP_USER_AGENT},
            timeout=settings.HTTP_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise UpstreamError(f"Geocoding service unreachable: {exc.__class__.__name__}") from exc
    if not resp.ok:
        raise UpstreamError(f"Geocoding service returned HTTP {resp.status_code}.")
    places = [Place(float(r["lat"]), float(r["lon"]), r.get("display_name", q)) for r in resp.json()]
    cache.set(ck, places, 24 * 3600)
    return places


def resolve(query: str) -> Place:
    places = search(query, limit=1)
    if not places:
        raise PlaceNotFound(f"Could not find a place called “{query}”.")
    return places[0]
