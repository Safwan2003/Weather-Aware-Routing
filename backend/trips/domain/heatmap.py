"""Trip-corridor sampling for the heatmap."""
from __future__ import annotations

from typing import Sequence

from .geometry import METERS_PER_MILE, LatLon, lateral_offsets, point_at
from .models import RouteGeometry

HEATMAP_HOURS = 49          # slider 0..48 inclusive
MAX_POINTS = 90
SPACING_MILES = 25.0
LATERAL_MILES = 10.0
GRID_DEG = 0.1              # de-duplication grid


def corridor_points(routes: Sequence[RouteGeometry], max_points: int = MAX_POINTS) -> list[LatLon]:
    """Points along every route plus lateral offsets, de-duplicated and capped."""
    seen: set[tuple[int, int]] = set()
    pts: list[LatLon] = []

    def add(p: LatLon) -> None:
        key = (round(p[0] / GRID_DEG), round(p[1] / GRID_DEG))
        if key not in seen:
            seen.add(key)
            pts.append(p)

    # Widen the spacing on long trips so we stay under the cap.
    longest = max((r.distance_m for r in routes), default=0) / METERS_PER_MILE
    spacing = max(SPACING_MILES, longest * len(routes) * 3 / max_points)

    for r in routes:
        a, b = r.coords[0], r.coords[-1]
        total = r.distance_m
        step = spacing * METERS_PER_MILE
        d = 0.0
        while d <= total + 1e-6:
            p = point_at(r.coords, r.cum_dist_m, min(d, total))
            add(p)
            for q in lateral_offsets(a, b, p, LATERAL_MILES):
                add(q)
            d += step
        add(r.coords[-1])
    if len(pts) > max_points:  # thin evenly rather than cutting off the end of the trip
        stride = len(pts) / max_points
        pts = [pts[int(i * stride)] for i in range(max_points)]
    return pts
