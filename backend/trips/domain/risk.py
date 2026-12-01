"""Weather risk classification.

Pure functions, no I/O. Thresholds come straight from the assessment table.
Lower bound inclusive, upper bound exclusive; the "No Travel" column keeps the
PDF's own operators (wind ``>=55``, rain ``>1.00``, snow ``>3.0``).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum


class Level(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return self.name.replace("_", " ").title()


# (threshold, level) pairs, evaluated from most to least severe.
# `strict` thresholds use ``>``; the others use ``>=``.
_WIND = ((55.0, Level.NO_TRAVEL, False), (45.0, Level.SEVERE, False),
         (35.0, Level.HIGH, False), (25.0, Level.MODERATE, False))
_RAIN = ((1.00, Level.NO_TRAVEL, True), (0.50, Level.SEVERE, False),
         (0.25, Level.HIGH, False), (0.10, Level.MODERATE, False))
_SNOW = ((3.0, Level.NO_TRAVEL, True), (2.0, Level.SEVERE, False),
         (1.0, Level.HIGH, False), (0.5, Level.MODERATE, False))

HEAVY_LOAD_LBS = 40_000      # wind 35-44 mph + load above this -> Severe
RESTRICTED_LOAD_LBS = 30_000  # wind 45-54 mph + load above this -> No Travel


def _classify(value: float, table) -> Level:
    for threshold, level, strict in table:
        if (value > threshold) if strict else (value >= threshold):
            return level
    return Level.LOW


def classify_wind(mph: float) -> Level:
    return _classify(mph, _WIND)


def classify_rain(in_per_hr: float) -> Level:
    return _classify(in_per_hr, _RAIN)


def classify_snow(in_per_hr: float) -> Level:
    return _classify(in_per_hr, _SNOW)


@dataclass(frozen=True)
class Assessment:
    level: Level
    wind: Level
    rain: Level
    snow: Level
    drivers: tuple[str, ...] = field(default_factory=tuple)


def assess(wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_lbs: float) -> Assessment:
    """Overall level for one checkpoint, including the load rules."""
    wind = classify_wind(wind_mph)
    rain = classify_rain(rain_in_hr)
    snow = classify_snow(snow_in_hr)
    level = max(wind, rain, snow)
    drivers: list[str] = []

    if level > Level.LOW:
        for name, lv in (("Wind", wind), ("Rain", rain), ("Snow", snow)):
            if lv == level:
                drivers.append(f"{name} {lv.label}")

    # Load rules escalate (never reduce) the level.
    if wind_mph >= 55:
        level = Level.NO_TRAVEL
    elif wind_mph >= 45 and load_lbs > RESTRICTED_LOAD_LBS:
        if level < Level.NO_TRAVEL:
            level = Level.NO_TRAVEL
            drivers.append(f"Wind 45–54 mph with load > {RESTRICTED_LOAD_LBS:,} lb")
    elif wind_mph >= 35 and load_lbs > HEAVY_LOAD_LBS:
        if level < Level.SEVERE:
            level = Level.SEVERE
            drivers.append(f"Wind 35–44 mph with load > {HEAVY_LOAD_LBS:,} lb")

    return Assessment(level, wind, rain, snow, tuple(drivers))
