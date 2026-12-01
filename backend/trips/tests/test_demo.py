from datetime import datetime, timezone
from unittest import mock

from django.test import SimpleTestCase

from trips import demo
from trips.providers.weather import HourlySeries

NOW = datetime(2026, 12, 2, 10, 5, tzinfo=timezone.utc)


def make_fetch(storm_corridor: int, storm_hour: int, wind=60.0):
    """Calm everywhere except one corridor, which gets a wind spike at ``storm_hour``."""
    def fetch(points, start, end):
        hours = int((end - start).total_seconds() // 3600) + 1
        out = []
        for i, _ in enumerate(points):
            wind_series = [5.0] * hours
            if i // demo.POINTS_PER_CORRIDOR == storm_corridor:
                wind_series[storm_hour] = wind
            out.append(HourlySeries(start, tuple(wind_series), (0.0,) * hours, (0.0,) * hours))
        return out
    return fetch


class PickDemoTests(SimpleTestCase):
    def test_picks_the_stormiest_corridor_and_departs_so_the_trip_meets_the_peak(self):
        r = demo.pick_demo(NOW, make_fetch(storm_corridor=3, storm_hour=10))
        self.assertEqual((r["origin"], r["destination"]), ("Amarillo, TX", "Oklahoma City, OK"))
        self.assertEqual(r["peak_level"], "No Travel")
        # first selectable hour is 11:00 UTC; the storm is at +10 h, inside the 5 h window starting +6 h
        self.assertEqual(r["departure"], "2026-12-02T17:00:00Z")

    def test_never_departs_in_the_past(self):
        r = demo.pick_demo(NOW, make_fetch(storm_corridor=1, storm_hour=1))
        self.assertEqual(r["departure"], "2026-12-02T11:00:00Z")

    def test_calm_weather_falls_back_to_the_default_example(self):
        r = demo.pick_demo(NOW, make_fetch(storm_corridor=0, storm_hour=0, wind=5.0))
        self.assertEqual(r["origin"], demo.DEFAULT.origin)
        self.assertEqual(r["peak_level"], "Low")


class DemoEndpointTests(SimpleTestCase):
    def test_endpoint_falls_back_when_weather_is_down(self):
        from django.core.cache import cache
        from rest_framework.test import APIClient
        from trips.errors import UpstreamError
        cache.clear()
        with mock.patch("trips.demo.pick_demo", side_effect=UpstreamError("down")):
            r = APIClient().get("/api/demo")
        cache.clear()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["origin"], demo.DEFAULT.origin)
