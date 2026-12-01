"""Orchestrates one trip analysis: routes -> checkpoints -> weather -> risk -> ranking."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Sequence

from .domain import heatmap as hm
from .domain.geometry import METERS_PER_MILE, LatLon, simplify
from .domain.models import Checkpoint, Place, RouteGeometry, RouteSummary
from .domain.recommend import Candidate, explain, rank, summarize
from .domain.risk import Level, assess
from .domain.sampling import build_checkpoints, nearest_hour_utc
from .providers import routing as routing_provider
from .providers import weather as weather_provider
from .providers.routing import TRACTOR_TRAILER_TARE_LB

MAX_CHECKPOINTS_PER_ROUTE = 150   # keeps long trips fast and inside weather-API limits
LEGAL_GROSS_LBS = 80_000          # US federal gross vehicle weight limit
ROUTE_NAMES = ("Route A", "Route B", "Route C")


@dataclass
class RouteResult:
    id: str
    name: str
    geometry: RouteGeometry
    checkpoints: list[Checkpoint]
    summary: RouteSummary
    arrival: datetime
    recommended: bool = False
    rank: int = 0
    reasons: list[str] = field(default_factory=list)

    @property
    def distance_miles(self) -> float:
        return self.geometry.distance_m / METERS_PER_MILE


@dataclass
class Analysis:
    routes: list[RouteResult]
    recommended_id: str
    corridor_points: list[LatLon]
    warnings: list[str]
    routing_profile: str = "truck"
    interval_miles: int = 25


def effective_interval(geoms: Sequence[RouteGeometry], requested: int, warnings: list[str]) -> int:
    """Widen the checkpoint spacing on very long trips so the request stays bounded."""
    longest = max(g.distance_m for g in geoms) / METERS_PER_MILE
    if longest / requested <= MAX_CHECKPOINTS_PER_ROUTE:
        return requested
    widened = int(math.ceil(longest / MAX_CHECKPOINTS_PER_ROUTE / 5) * 5)
    warnings.append(f"Checkpoint spacing was widened from {requested} to {widened} miles to keep this "
                    f"{round(longest):,}-mile trip fast and within weather-service limits.")
    return widened


def apply_weather(checkpoints: Sequence[Checkpoint], series, load_lbs: float) -> None:
    for cp, s in zip(checkpoints, series):
        cp.weather = s.at(nearest_hour_utc(cp.eta))
        a = assess(cp.weather.wind_mph, cp.weather.rain_in_hr, cp.weather.snow_in_hr, load_lbs)
        cp.level, cp.drivers = a.level, a.drivers


def analyze(origin: Place, destination: Place, departure: datetime, load_lbs: float,
            interval_miles: int,
            get_routes: Callable | None = None,
            fetch_hourly: Callable | None = None) -> Analysis:
    get_routes = get_routes or routing_provider.get_routes
    fetch_hourly = fetch_hourly or weather_provider.fetch_hourly
    geoms, warnings, profile = get_routes(origin, destination, load_lbs)

    interval_miles = effective_interval(geoms, interval_miles, warnings)
    gross = load_lbs + TRACTOR_TRAILER_TARE_LB
    if gross > LEGAL_GROSS_LBS:
        warnings.append(f"Estimated gross weight {round(gross):,} lb is over the {LEGAL_GROSS_LBS:,} lb federal limit. "
                        "An overweight permit and a restricted route are likely required.")

    per_route = [build_checkpoints(g, departure, interval_miles) for g in geoms]

    # One batched weather lookup for every checkpoint of every route.
    flat = [(cp.lat, cp.lon) for cps in per_route for cp in cps]
    etas = [nearest_hour_utc(cp.eta) for cps in per_route for cp in cps]
    series = fetch_hourly(flat, min(etas), max(etas))

    results: list[RouteResult] = []
    offset = 0
    for i, (g, cps) in enumerate(zip(geoms, per_route)):
        apply_weather(cps, series[offset:offset + len(cps)], load_lbs)
        offset += len(cps)
        results.append(RouteResult(
            id=f"route-{i + 1}", name=ROUTE_NAMES[i], geometry=g, checkpoints=cps,
            summary=summarize(cps), arrival=cps[-1].eta))

    cands = [Candidate(r.id, r.summary, r.geometry.duration_s) for r in results]
    ordered = rank(cands)
    names = {r.id: r.name for r in results}
    by_id = {r.id: r for r in results}
    for position, c in enumerate(ordered, start=1):
        by_id[c.route_id].rank = position
    best = by_id[ordered[0].route_id]
    best.recommended = True
    best.reasons = explain(ordered[0], ordered[1:], names)
    if best.summary.miles(Level.NO_TRAVEL) > 0:
        warnings.append("Every route crosses a No Travel zone at the planned time. "
                        "Consider a different departure time.")

    return Analysis(results, best.id, hm.corridor_points([r.geometry for r in results]), warnings, profile, interval_miles)


def heatmap_levels(points: Sequence[LatLon], start: datetime, load_lbs: float,
                   fetch_hourly: Callable | None = None) -> tuple[datetime, list[list[int]]]:
    """Risk level (0-4) for each point for each of the 49 hours from ``start``."""
    fetch_hourly = fetch_hourly or weather_provider.fetch_hourly
    t0 = nearest_hour_utc(start)
    t1 = t0 + timedelta(hours=hm.HEATMAP_HOURS - 1)
    series = fetch_hourly(points, t0, t1)
    matrix: list[list[int]] = []
    for s in series:
        row = []
        for h in range(hm.HEATMAP_HOURS):
            w = s.at(t0 + timedelta(hours=h))
            row.append(int(assess(w.wind_mph, w.rain_in_hr, w.snow_in_hr, load_lbs).level))
        matrix.append(row)
    return t0, matrix


def simplified_path(g: RouteGeometry) -> list[LatLon]:
    return [(round(a, 5), round(b, 5)) for a, b in simplify(g.coords, 0.0006)]
