"""Pick a live example trip whose corridor has visible weather risk in the next 48 hours."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Sequence

from django.core.cache import cache

from .domain.risk import Level, assess
from .domain.sampling import nearest_hour_utc
from .providers import weather as weather_provider

DEMO_LOAD_LBS = 42_000
HOURS = 48
POINTS_PER_CORRIDOR = 8
CACHE_SECONDS = 20 * 60


@dataclass(frozen=True)
class Corridor:
    origin: str
    destination: str
    a: tuple[float, float]
    b: tuple[float, float]


CORRIDORS: tuple[Corridor, ...] = (
    Corridor("Los Angeles, CA", "Las Vegas, NV", (34.05, -118.24), (36.17, -115.14)),
    Corridor("Cheyenne, WY", "Rock Springs, WY", (41.14, -104.82), (41.59, -109.20)),
    Corridor("Denver, CO", "Salt Lake City, UT", (39.74, -104.99), (40.76, -111.89)),
    Corridor("Amarillo, TX", "Oklahoma City, OK", (35.22, -101.83), (35.47, -97.52)),
    Corridor("Chicago, IL", "Minneapolis, MN", (41.88, -87.63), (44.98, -93.27)),
    Corridor("Buffalo, NY", "Cleveland, OH", (42.89, -78.88), (41.50, -81.69)),
    Corridor("Seattle, WA", "Spokane, WA", (47.61, -122.33), (47.66, -117.43)),
    Corridor("Billings, MT", "Rapid City, SD", (45.78, -108.50), (44.08, -103.23)),
    Corridor("Dallas, TX", "Memphis, TN", (32.78, -96.80), (35.15, -90.05)),
    Corridor("Phoenix, AZ", "Albuquerque, NM", (33.45, -112.07), (35.08, -106.65)),
)
DEFAULT = CORRIDORS[0]


def _line(a, b, n=POINTS_PER_CORRIDOR):
    return [(a[0] + (b[0] - a[0]) * i / (n - 1), a[1] + (b[1] - a[1]) * i / (n - 1)) for i in range(n)]


def pick_demo(now: datetime | None = None, fetch_hourly: Callable | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    fetch_hourly = fetch_hourly or weather_provider.fetch_hourly
    t0 = nearest_hour_utc(now + timedelta(minutes=45))          # first selectable departure hour
    t1 = t0 + timedelta(hours=HOURS)

    pts: list[tuple[float, float]] = []
    for c in CORRIDORS:
        pts += _line(c.a, c.b)
    series = fetch_hourly(pts, t0, t1)

    best = None
    for ci, c in enumerate(CORRIDORS):
        sl = series[ci * POINTS_PER_CORRIDOR:(ci + 1) * POINTS_PER_CORRIDOR]
        worst: list[int] = []
        for h in range(HOURS):
            t = t0 + timedelta(hours=h)
            lv = 0
            for s in sl:
                w = s.at(t)
                lv = max(lv, int(assess(w.wind_mph, w.rain_in_hr, w.snow_in_hr, DEMO_LOAD_LBS).level))
            worst.append(lv)
        score = sum(l * l for l in worst)
        if best is None or score > best[0]:
            best = (score, c, worst)

    score, corridor, worst = best
    if score == 0:  # calm everywhere: fall back to a fixed, sensible example
        return _result(DEFAULT, t0, 0, 0, t0)
    peak = max(worst)
    # Leave at the start of the 5-hour window with the most accumulated risk (earliest on ties),
    # so the truck is actually driving through the weather.
    window = 5
    start = max(range(HOURS - window + 1), key=lambda h: (sum(worst[h:h + window]), -h))
    depart = t0 + timedelta(hours=start)
    return _result(corridor, depart, peak, sum(1 for l in worst if l >= 1), t0)


def _result(c: Corridor, depart: datetime, peak: int, risky_hours: int, t0: datetime) -> dict:
    return {
        "origin": c.origin, "destination": c.destination,
        "departure": depart.isoformat().replace("+00:00", "Z"),
        "load_lbs": DEMO_LOAD_LBS,
        "peak_level": Level(peak).label, "risky_hours": risky_hours,
        "note": (f"Live example: {Level(peak).label} weather is forecast on this corridor in the next 48 hours."
                 if peak > 0 else "Example trip. Weather is calm right now."),
    }


def cached_demo() -> dict:
    hit = cache.get("demo-trip")
    if hit is None:
        hit = pick_demo()
        cache.set("demo-trip", hit, CACHE_SECONDS)
    return hit
