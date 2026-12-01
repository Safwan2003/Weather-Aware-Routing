"""Checkpoint placement and ETA calculation."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable

from .geometry import METERS_PER_MILE, point_at, value_at
from .models import Checkpoint, RouteGeometry

ALLOWED_INTERVALS = (10, 25, 50)


def checkpoint_miles(total_miles: float, interval: float) -> list[float]:
    """0, k, 2k, … and always the destination."""
    if interval <= 0:
        raise ValueError("interval must be positive")
    miles: list[float] = []
    m = 0.0
    while m < total_miles - 1e-6:
        miles.append(round(m, 6))
        m += interval
    miles.append(total_miles)
    return miles


def build_checkpoints(route: RouteGeometry, departure: datetime, interval: float) -> list[Checkpoint]:
    total_miles = route.distance_m / METERS_PER_MILE
    marks = checkpoint_miles(total_miles, interval)
    cps: list[Checkpoint] = []
    for i, mile in enumerate(marks):
        dist = mile * METERS_PER_MILE
        lat, lon = point_at(route.coords, route.cum_dist_m, dist)
        secs = value_at(route.cum_dist_m, route.cum_time_s, dist)
        nxt = marks[i + 1] if i + 1 < len(marks) else mile
        cps.append(Checkpoint(
            index=i, mile=round(mile, 2), lat=lat, lon=lon,
            eta=departure + timedelta(seconds=secs),
            # the final (destination) checkpoint has no stretch of its own
            segment_miles=round(max(0.0, nxt - mile), 3),
        ))
    return cps


def nearest_hour_utc(dt: datetime) -> datetime:
    """Round to the nearest whole UTC hour (naive-safe: dt must be aware)."""
    from datetime import timezone
    utc = dt.astimezone(timezone.utc)
    rounded = utc.replace(minute=0, second=0, microsecond=0)
    if utc.minute >= 30:
        rounded += timedelta(hours=1)
    return rounded


def hours_needed(etas: Iterable[datetime]) -> tuple[datetime, datetime]:
    hrs = [nearest_hour_utc(e) for e in etas]
    return min(hrs), max(hrs)
