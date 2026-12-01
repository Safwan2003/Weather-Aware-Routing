"""Open-Meteo hourly forecast provider (batched, cached)."""
from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Sequence

import requests
from django.conf import settings
from django.core.cache import cache

from ..domain.geometry import LatLon
from ..domain.models import WeatherSample
from ..domain.sampling import nearest_hour_utc
from ..errors import ForecastRangeError, UpstreamError

log = logging.getLogger(__name__)

CHUNK = 100                 # locations per request
GRID = 1                    # decimals kept on lat/lon (0.1°, matches model resolution)
MAX_FORECAST_DAYS = 15
MAX_PAST_DAYS = 30
_session = requests.Session()

RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
MAX_BACKOFF_S = 4.0


@dataclass(frozen=True)
class HourlySeries:
    """Hourly wind/rain/snow for one location, starting at ``start`` (UTC)."""
    start: datetime
    wind: tuple[float, ...]
    rain: tuple[float, ...]
    snow: tuple[float, ...]

    def at(self, hour: datetime) -> WeatherSample:
        i = int((hour - self.start).total_seconds() // 3600)
        i = max(0, min(i, len(self.wind) - 1))   # clamp: edge hours of the requested window
        return WeatherSample(self.wind[i], self.rain[i], self.snow[i])


def _key(p: LatLon) -> tuple[float, float]:
    return round(p[0], GRID), round(p[1], GRID)


def check_range(start: datetime, end: datetime) -> None:
    today = datetime.now(timezone.utc).date()
    if start.date() < today - timedelta(days=MAX_PAST_DAYS):
        raise ForecastRangeError("Departure is too far in the past for weather data.")
    if end.date() > today + timedelta(days=MAX_FORECAST_DAYS):
        raise ForecastRangeError(
            f"Weather forecasts only reach {MAX_FORECAST_DAYS} days ahead; "
            "choose an earlier departure or a shorter trip.")


def _get_with_retry(params: dict) -> requests.Response:
    """GET with exponential backoff on rate limits and transient upstream failures."""
    delay = 1.0
    last: requests.Response | None = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            resp = _session.get(settings.OPEN_METEO_URL, params=params, timeout=settings.HTTP_TIMEOUT)
        except requests.RequestException as exc:
            log.warning("weather request failed (%s), attempt %d", exc.__class__.__name__, attempt + 1)
            resp = None
        else:
            if resp.status_code not in RETRY_STATUSES:
                return resp
            last = resp
        if attempt < MAX_ATTEMPTS - 1:
            wait = delay
            if resp is not None and resp.headers.get("Retry-After", "").isdigit():
                wait = max(wait, float(resp.headers["Retry-After"]))
            time.sleep(min(wait, MAX_BACKOFF_S))
            delay *= 2
    if last is not None and last.status_code == 429:
        raise UpstreamError("The weather service is busy right now. Please wait a minute and try again.")
    raise UpstreamError("The weather service is not responding. Please try again shortly.")


def _fetch_chunk(points: Sequence[tuple[float, float]], d0: date, d1: date) -> list[dict]:
    params = {
        "latitude": ",".join(f"{p[0]:.1f}" for p in points),
        "longitude": ",".join(f"{p[1]:.1f}" for p in points),
        "hourly": "wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph", "precipitation_unit": "inch",
        "timezone": "UTC", "start_date": d0.isoformat(), "end_date": d1.isoformat(),
    }
    resp = _get_with_retry(params)
    if resp.status_code == 400:
        raise ForecastRangeError("Weather service rejected the requested time range.")
    if not resp.ok:
        raise UpstreamError("The weather service returned an unexpected response. Please try again.")
    data = resp.json()
    return data if isinstance(data, list) else [data]


def _series(entry: dict) -> HourlySeries:
    h = entry["hourly"]
    z = lambda v: float(v) if v is not None else 0.0  # noqa: E731
    rain = tuple(z(r) + z(s) for r, s in zip(h["rain"], h["showers"]))
    return HourlySeries(
        start=datetime.fromisoformat(h["time"][0]).replace(tzinfo=timezone.utc),
        wind=tuple(z(v) for v in h["wind_speed_10m"]),
        rain=rain,
        snow=tuple(z(v) for v in h["snowfall"]),
    )


def fetch_hourly(points: Sequence[LatLon], start: datetime, end: datetime) -> list[HourlySeries]:
    """One series per input point (same order). ``start``/``end`` are UTC datetimes."""
    start, end = nearest_hour_utc(start), nearest_hour_utc(end)
    check_range(start, end)
    d0, d1 = start.date(), end.date()
    keys = [_key(p) for p in points]
    unique = list(dict.fromkeys(keys))

    found: dict[tuple[float, float], HourlySeries] = {}
    missing: list[tuple[float, float]] = []
    for k in unique:
        hit = cache.get(f"wx:{k[0]}:{k[1]}:{d0}:{d1}")
        if hit is not None:
            found[k] = hit
        else:
            missing.append(k)

    chunks = [missing[i:i + CHUNK] for i in range(0, len(missing), CHUNK)]
    if chunks:
        with ThreadPoolExecutor(max_workers=min(4, len(chunks))) as pool:
            results = list(pool.map(lambda c: _fetch_chunk(c, d0, d1), chunks))
        for chunk, entries in zip(chunks, results):
            if len(entries) != len(chunk):
                raise UpstreamError("Weather service returned an unexpected response.")
            for k, entry in zip(chunk, entries):
                s = _series(entry)
                found[k] = s
                cache.set(f"wx:{k[0]}:{k[1]}:{d0}:{d1}", s, settings.WEATHER_CACHE_SECONDS)
    return [found[k] for k in keys]
