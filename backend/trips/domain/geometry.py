"""Geometry helpers: distances, interpolation along a path, simplification."""
from __future__ import annotations

import math
from bisect import bisect_right
from typing import Sequence

EARTH_RADIUS_M = 6_371_008.8
METERS_PER_MILE = 1609.344

LatLon = tuple[float, float]


def haversine_m(a: LatLon, b: LatLon) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def cumulative(values: Sequence[float]) -> list[float]:
    """[a, b, c] -> [0, a, a+b, a+b+c]"""
    out = [0.0]
    for v in values:
        out.append(out[-1] + v)
    return out


def interpolate_at(cum: Sequence[float], target: float) -> tuple[int, float]:
    """Return (segment index, fraction 0..1) where ``cum[i] <= target <= cum[i+1]``."""
    if target <= cum[0]:
        return 0, 0.0
    if target >= cum[-1]:
        return len(cum) - 2, 1.0
    i = bisect_right(cum, target) - 1
    span = cum[i + 1] - cum[i]
    return i, (target - cum[i]) / span if span > 0 else 0.0


def value_at(cum_dist: Sequence[float], series: Sequence[float], target_dist: float) -> float:
    """Linearly interpolate a per-vertex series (same length as cum_dist) at a distance."""
    i, f = interpolate_at(cum_dist, target_dist)
    return series[i] + (series[i + 1] - series[i]) * f


def point_at(coords: Sequence[LatLon], cum_dist: Sequence[float], target_dist: float) -> LatLon:
    i, f = interpolate_at(cum_dist, target_dist)
    (la1, lo1), (la2, lo2) = coords[i], coords[i + 1]
    return la1 + (la2 - la1) * f, lo1 + (lo2 - lo1) * f


def simplify(coords: Sequence[LatLon], tolerance_deg: float = 0.0005) -> list[LatLon]:
    """Iterative Douglas–Peucker (planar approximation, fine at route scale)."""
    n = len(coords)
    if n < 3:
        return list(coords)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        lo, hi = stack.pop()
        (ay, ax), (by, bx) = coords[lo], coords[hi]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy)
        best, idx = -1.0, -1
        for k in range(lo + 1, hi):
            py, px = coords[k]
            d = (math.hypot(px - ax, py - ay) if norm == 0
                 else abs(dy * (px - ax) - dx * (py - ay)) / norm)
            if d > best:
                best, idx = d, k
        if best > tolerance_deg and idx != -1:
            keep[idx] = True
            stack.append((lo, idx))
            stack.append((idx, hi))
    return [c for c, k in zip(coords, keep) if k]


def offset_point(a: LatLon, b: LatLon, fraction: float, lateral_ratio: float) -> LatLon:
    """Point at ``fraction`` along a->b, pushed perpendicular by ``lateral_ratio`` * |ab|.

    Positive ratio pushes to the left of the direction of travel.
    """
    lat = a[0] + (b[0] - a[0]) * fraction
    lon = a[1] + (b[1] - a[1]) * fraction
    cos_lat = math.cos(math.radians((a[0] + b[0]) / 2)) or 1e-9
    dx = (b[1] - a[1]) * cos_lat   # east component (degrees, scaled)
    dy = b[0] - a[0]               # north component
    # left-hand perpendicular of (dx, dy) is (-dy, dx)
    return lat + lateral_ratio * dx, lon + lateral_ratio * (-dy) / cos_lat


def path_similarity_m(a: Sequence[LatLon], b: Sequence[LatLon], samples: int = 30) -> float:
    """Mean distance (m) from evenly spaced points of ``a`` to the closest vertex of ``b``.

    Small value = near-identical paths. ``b`` should be reasonably dense.
    """
    def pick(path: Sequence[LatLon]) -> list[LatLon]:
        step = max(1, len(path) // samples)
        return list(path[::step])

    pa, pb = pick(a), list(b)
    if len(pb) > 4000:
        pb = pb[:: len(pb) // 4000]
    total = 0.0
    for p in pa:
        total += min(haversine_m(p, q) for q in pb)
    return total / len(pa)


def lateral_offsets(a: LatLon, b: LatLon, point: LatLon, miles: float) -> list[LatLon]:
    """Two points ``miles`` either side of ``point``, perpendicular to a->b."""
    cos_lat = math.cos(math.radians(point[0])) or 1e-9
    dx = (b[1] - a[1]) * cos_lat
    dy = b[0] - a[0]
    norm = math.hypot(dx, dy) or 1e-9
    deg = miles * METERS_PER_MILE / 111_320.0
    ux, uy = -dy / norm, dx / norm  # left-hand unit vector (east, north)
    return [
        (point[0] + uy * deg, point[1] + ux * deg / cos_lat),
        (point[0] - uy * deg, point[1] - ux * deg / cos_lat),
    ]
