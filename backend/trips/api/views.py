from __future__ import annotations

from django.conf import settings
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from .. import analysis as svc
from .. import demo as demo_mod
from ..domain.risk import Level
from ..errors import TripError
from ..providers import geocoding
from ..providers.routing import TRACTOR_TRAILER_TARE_LB
from .throttles import AnalyzeThrottle, GeocodeThrottle, HeatmapThrottle
from .serializers import AnalyzeRequest, HeatmapRequest

LEVELS = [lv.label for lv in Level]


def _iso(dt) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def _route_json(r: svc.RouteResult) -> dict:
    s = r.summary
    return {
        "id": r.id, "name": r.name, "rank": r.rank, "recommended": r.recommended,
        "reasons": r.reasons,
        "distance_miles": round(r.distance_miles, 1),
        "duration_s": round(r.geometry.duration_s),
        "arrival": _iso(r.arrival),
        "geometry": svc.simplified_path(r.geometry),
        "summary": {
            "miles_by_level": {lv.label: round(s.miles(lv), 1) for lv in Level},
            "avg_risk": round(s.avg_risk, 2),
            "worst_level": int(max((cp.level for cp in r.checkpoints), default=Level.LOW)),
        },
        "checkpoints": [{
            "index": cp.index, "mile": cp.mile, "lat": round(cp.lat, 5), "lon": round(cp.lon, 5),
            "eta": _iso(cp.eta), "segment_miles": cp.segment_miles,
            "wind_mph": round(cp.weather.wind_mph, 1), "rain_in_hr": round(cp.weather.rain_in_hr, 3),
            "snow_in_hr": round(cp.weather.snow_in_hr, 2),
            "level": int(cp.level), "level_name": cp.level.label, "drivers": list(cp.drivers),
        } for cp in r.checkpoints],
    }


def _error(exc: TripError) -> Response:
    return Response({"error": str(exc)}, status=exc.status)


@api_view(["GET"])
@throttle_classes([GeocodeThrottle])
def geocode(request):
    try:
        places = geocoding.search(request.query_params.get("q", ""))
    except TripError as exc:
        return _error(exc)
    return Response([{"label": p.label, "lat": p.lat, "lon": p.lon} for p in places])


@api_view(["POST"])
@throttle_classes([AnalyzeThrottle])
def analyze(request):
    ser = AnalyzeRequest(data=request.data)
    try:
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        result = svc.analyze(d["origin"], d["destination"], d["departure"],
                             d["load_lbs"], d["interval_miles"])
    except TripError as exc:
        return _error(exc)
    return Response({
        "origin": {"lat": d["origin"].lat, "lon": d["origin"].lon, "label": d["origin"].label},
        "destination": {"lat": d["destination"].lat, "lon": d["destination"].lon, "label": d["destination"].label},
        "departure": _iso(d["departure"]), "load_lbs": d["load_lbs"],
        "interval_miles": result.interval_miles, "requested_interval_miles": d["interval_miles"], "levels": LEVELS,
        "routes": [_route_json(r) for r in result.routes],
        "recommended_route_id": result.recommended_id,
        "corridor_points": [[round(a, 4), round(b, 4)] for a, b in result.corridor_points],
        "warnings": result.warnings,
        "routing_profile": result.routing_profile,
        "truck": {"height_m": settings.TRUCK_HEIGHT_M, "width_m": settings.TRUCK_WIDTH_M,
                  "length_m": settings.TRUCK_LENGTH_M,
                  "gross_lbs": round(d["load_lbs"] + TRACTOR_TRAILER_TARE_LB)},
    })


@api_view(["POST"])
@throttle_classes([HeatmapThrottle])
def heatmap(request):
    ser = HeatmapRequest(data=request.data)
    try:
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        t0, matrix = svc.heatmap_levels([tuple(p) for p in d["points"]], d["start"], d["load_lbs"])
    except TripError as exc:
        return _error(exc)
    return Response({
        "start": _iso(t0), "hours": len(matrix[0]),
        "points": [{"lat": p[0], "lon": p[1], "levels": row} for p, row in zip(d["points"], matrix)],
    })


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


@api_view(["GET"])
@throttle_classes([GeocodeThrottle])
def demo(request):
    """A live example trip with visible weather risk; falls back to a fixed example on failure."""
    try:
        return Response(demo_mod.cached_demo())
    except TripError:
        fallback = demo_mod.DEFAULT
        return Response({"origin": fallback.origin, "destination": fallback.destination, "departure": None,
                         "load_lbs": demo_mod.DEMO_LOAD_LBS, "peak_level": "Low", "risky_hours": 0,
                         "note": "Example trip."})
