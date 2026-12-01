"""OSRM routing provider with via-point synthesis to guarantee up to three options."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Sequence

import requests
from django.conf import settings

from ..domain.geometry import (LatLon, cumulative, haversine_m, offset_point,
                               path_similarity_m)
from ..domain.models import Place, RouteGeometry
from ..errors import TripError, UnroutableError, UpstreamError


class TruckRoutingUnavailable(TripError):
    """Truck router cannot serve this trip (e.g. too long); caller may fall back."""
    status = 422

log = logging.getLogger(__name__)

TARGET_ROUTES = 3
MIN_DISTINCT_M = 3_000          # paths closer than this (mean) are "the same route"
MIN_DISTANCE_DELTA = 0.02       # …unless lengths differ by >2 %
MAX_DURATION_RATIO = 1.6        # drop routes slower than this multiple of the fastest
MAX_DISTANCE_RATIO = 1.5        # …or longer than this multiple of the shortest
_session = requests.Session()

LB_PER_TONNE = 2204.62
TRACTOR_TRAILER_TARE_LB = 33_000   # empty 5-axle tractor + 53 ft trailer


def decode_polyline6(encoded: str) -> list[LatLon]:
    """Valhalla shape encoding (Google polyline, 1e-6 precision) -> [(lat, lon)]."""
    coords: list[LatLon] = []
    i = lat = lon = 0
    while i < len(encoded):
        for axis in (0, 1):
            shift = result = 0
            while True:
                b = ord(encoded[i]) - 63
                i += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if axis == 0:
                lat += delta
            else:
                lon += delta
        coords.append((lat / 1e6, lon / 1e6))
    return coords


def _truck_options(load_lbs: float) -> dict:
    gross_t = (load_lbs + TRACTOR_TRAILER_TARE_LB) / LB_PER_TONNE
    return {"truck": {
        "weight": round(gross_t, 2),
        "height": settings.TRUCK_HEIGHT_M, "width": settings.TRUCK_WIDTH_M,
        "length": settings.TRUCK_LENGTH_M, "axle_load": round(min(gross_t / 4, 11.0), 2),
        "hazmat": False,
    }}


def _parse_valhalla_trip(trip: dict) -> RouteGeometry:
    """Per-vertex cumulative distance/time from the shape + maneuver durations."""
    coords: list[LatLon] = []
    times: list[float] = []          # per-segment seconds
    for leg in trip["legs"]:
        shape = decode_polyline6(leg["shape"])
        seg_d = [haversine_m(shape[k], shape[k + 1]) for k in range(len(shape) - 1)]
        seg_t = [0.0] * len(seg_d)
        for m in leg["maneuvers"]:
            lo, hi = m["begin_shape_index"], m["end_shape_index"]
            span = sum(seg_d[lo:hi])
            for k in range(lo, hi):   # spread the maneuver's time over its length
                seg_t[k] = m["time"] * (seg_d[k] / span if span > 0 else 1 / max(1, hi - lo))
        coords += shape if not coords else shape[1:]
        times += seg_t
    dists = [haversine_m(coords[k], coords[k + 1]) for k in range(len(coords) - 1)]
    return RouteGeometry(coords, cumulative(dists), cumulative(times))


def _call_valhalla(points: Sequence[LatLon], alternatives: bool, load_lbs: float) -> list[RouteGeometry]:
    body = {
        "locations": [{"lat": la, "lon": lo, "type": "break"} for la, lo in points],
        "costing": "truck", "costing_options": _truck_options(load_lbs), "units": "kilometers",
    }
    if alternatives:
        body["alternates"] = 2
    try:
        resp = _session.post(f"{settings.VALHALLA_URL}/route", json=body,
                             headers={"User-Agent": settings.HTTP_USER_AGENT}, timeout=settings.HTTP_TIMEOUT)
    except requests.RequestException as exc:
        raise UpstreamError(f"Truck routing service unreachable: {exc.__class__.__name__}") from exc
    if resp.status_code == 400:
        msg = resp.json().get("error", "")
        if "distance" in msg:
            raise TruckRoutingUnavailable(msg)
        raise UnroutableError("No drivable truck route found between those places.")
    if not resp.ok:
        raise UpstreamError(f"Truck routing service returned HTTP {resp.status_code}.")
    data = resp.json()
    trips = [data["trip"]] + [a["trip"] for a in data.get("alternates", [])]
    return [_parse_valhalla_trip(t) for t in trips]


def _fmt(points: Sequence[LatLon]) -> str:
    return ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)


def _call(points: Sequence[LatLon], alternatives: bool) -> list[RouteGeometry]:
    url = f"{settings.OSRM_BASE_URL}/route/v1/driving/{_fmt(points)}"
    params = {"overview": "full", "geometries": "geojson", "steps": "false",
              "annotations": "distance,duration",
              "alternatives": "3" if alternatives else "false"}
    try:
        resp = _session.get(url, params=params, timeout=settings.HTTP_TIMEOUT)
    except requests.RequestException as exc:
        raise UpstreamError(f"Routing service unreachable: {exc.__class__.__name__}") from exc
    if resp.status_code == 400 or (resp.ok and resp.json().get("code") in ("NoRoute", "NoSegment")):
        raise UnroutableError("No drivable route found between those places.")
    if not resp.ok:
        raise UpstreamError(f"Routing service returned HTTP {resp.status_code}.")
    return [_parse(r) for r in resp.json().get("routes", [])]


def _parse(route: dict) -> RouteGeometry:
    coords = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
    dists: list[float] = []
    times: list[float] = []
    for leg in route["legs"]:
        ann = leg["annotation"]
        dists += ann["distance"]
        times += ann["duration"]
    if len(dists) != len(coords) - 1:  # defensive: fall back to haversine + proportional time
        dists = [haversine_m(coords[i], coords[i + 1]) for i in range(len(coords) - 1)]
        total = sum(dists) or 1.0
        times = [route["duration"] * d / total for d in dists]
    return RouteGeometry(coords, cumulative(dists), cumulative(times))


def _drop_detours(routes: Sequence[RouteGeometry]) -> list[RouteGeometry]:
    """Remove routes that are impractically slower or longer than the best alternative."""
    if not routes:
        return []
    fastest = min(r.duration_s for r in routes)
    shortest = min(r.distance_m for r in routes)
    return [r for r in routes if r.duration_s <= fastest * MAX_DURATION_RATIO and r.distance_m <= shortest * MAX_DISTANCE_RATIO]


def _is_new(candidate: RouteGeometry, existing: Sequence[RouteGeometry]) -> bool:
    for e in existing:
        close = path_similarity_m(candidate.coords, e.coords) < MIN_DISTINCT_M
        similar_len = abs(candidate.distance_m - e.distance_m) / max(e.distance_m, 1) < MIN_DISTANCE_DELTA
        if close and similar_len:
            return False
    return True


def get_routes(origin: Place, destination: Place, load_lbs: float = 0.0) -> tuple[list[RouteGeometry], list[str], str]:
    """Up to three distinct routes plus any warnings.

    Truck profile (Valhalla: height/weight/length aware) is preferred. If it cannot serve the
    trip (distance cap, outage) we fall back to OSRM's car profile and say so.
    """
    warnings: list[str] = []
    call = _call_osrm_wrapper
    if settings.ROUTING_PROVIDER == "valhalla":
        def call(pts, alt):
            return _call_valhalla(pts, alt, load_lbs)
        try:
            routes = call([origin.latlon, destination.latlon], True)
        except (TruckRoutingUnavailable, UpstreamError) as exc:
            log.warning("truck routing unavailable, falling back to OSRM: %s", exc)
            warnings.append("Truck routing was unavailable for this trip, so standard (car) road routing "
                            "was used. Check height/weight restrictions manually.")
            call, routes = _call_osrm_wrapper, None
    else:
        routes = None
    profile = "truck" if call is not _call_osrm_wrapper else "car"
    if routes is None:
        routes = call([origin.latlon, destination.latlon], True)
    distinct, warnings = _finish(origin, destination, routes, call, warnings)
    return distinct, warnings, profile


def _call_osrm_wrapper(points, alternatives):
    return _call(points, alternatives)


def _finish(origin, destination, routes, call, warnings):
    a, b = origin.latlon, destination.latlon
    if not routes:
        raise UnroutableError("No drivable route found between those places.")
    distinct: list[RouteGeometry] = []
    for r in routes:
        if _is_new(r, distinct):
            distinct.append(r)
    distinct = _drop_detours(distinct)

    if len(distinct) < TARGET_ROUTES:
        # Force diversity: route via points pushed to either side of the midpoint.
        vias = [offset_point(a, b, 0.5, s * ratio) for ratio in (0.12, 0.24) for s in (1, -1)]

        def via_route(v: LatLon) -> RouteGeometry | None:
            try:
                got = call([a, v, b], False)
                return got[0] if got else None
            except (TripError, requests.RequestException) as exc:
                log.info("via route failed: %s", exc)
                return None

        with ThreadPoolExecutor(max_workers=len(vias)) as pool:
            extras = list(pool.map(via_route, vias))
        for r in extras:
            if r is None or len(distinct) >= TARGET_ROUTES:
                continue
            if _is_new(r, distinct) and any(x is r for x in _drop_detours(distinct + [r])):
                distinct.append(r)

    if len(distinct) < TARGET_ROUTES:
        warnings.append(f"Only {len(distinct)} distinct route(s) could be generated for this trip.")
    distinct.sort(key=lambda r: r.duration_s)
    return distinct[:TARGET_ROUTES], warnings
