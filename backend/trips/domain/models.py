"""Plain data containers shared by providers and the domain."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .geometry import LatLon
from .risk import Level


@dataclass(frozen=True)
class Place:
    lat: float
    lon: float
    label: str = ""

    @property
    def latlon(self) -> LatLon:
        return (self.lat, self.lon)


@dataclass
class RouteGeometry:
    """A routable path with per-vertex cumulative distance (m) and time (s)."""
    coords: list[LatLon]
    cum_dist_m: list[float]
    cum_time_s: list[float]

    @property
    def distance_m(self) -> float:
        return self.cum_dist_m[-1]

    @property
    def duration_s(self) -> float:
        return self.cum_time_s[-1]


@dataclass(frozen=True)
class WeatherSample:
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass
class Checkpoint:
    index: int
    mile: float
    lat: float
    lon: float
    eta: datetime
    segment_miles: float = 0.0
    weather: WeatherSample | None = None
    level: Level = Level.LOW
    drivers: tuple[str, ...] = ()


@dataclass
class RouteSummary:
    miles_by_level: dict[Level, float] = field(default_factory=dict)
    avg_risk: float = 0.0

    def miles(self, level: Level) -> float:
        return self.miles_by_level.get(level, 0.0)
