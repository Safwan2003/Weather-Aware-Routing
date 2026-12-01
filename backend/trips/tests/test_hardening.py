from datetime import datetime, timezone
from unittest import mock

import requests
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from trips import analysis
from trips.domain import geometry as g
from trips.domain.models import Place, RouteGeometry
from trips.errors import UpstreamError
from trips.providers import routing, weather

MI = g.METERS_PER_MILE


def route(miles, mph, n=61, shift=0.0):
    coords = [(40 + i * (miles / 69.0) / (n - 1), -90.0 + shift) for i in range(n)]
    return RouteGeometry(coords, g.cumulative([miles * MI / (n - 1)] * (n - 1)),
                         g.cumulative([(miles / mph) * 3600 / (n - 1)] * (n - 1)))


def resp(status, headers=None, body=None):
    r = mock.Mock(spec=requests.Response)
    r.status_code, r.ok, r.headers = status, status < 400, headers or {}
    r.json.return_value = body if body is not None else [{"hourly": {}}]
    return r


@mock.patch("trips.providers.weather.time.sleep")
class WeatherRetryTests(SimpleTestCase):
    def test_retries_rate_limit_then_succeeds(self, sleep):
        with mock.patch.object(weather._session, "get", side_effect=[resp(429), resp(429), resp(200)]) as get:
            out = weather._get_with_retry({})
        self.assertEqual(out.status_code, 200)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_gives_up_with_friendly_message(self, sleep):
        with mock.patch.object(weather._session, "get", return_value=resp(429)):
            with self.assertRaises(UpstreamError) as ctx:
                weather._get_with_retry({})
        self.assertIn("busy", str(ctx.exception))
        self.assertNotIn("429", str(ctx.exception))

    def test_network_errors_are_retried_too(self, sleep):
        with mock.patch.object(weather._session, "get", side_effect=[requests.ConnectionError(), resp(200)]):
            self.assertEqual(weather._get_with_retry({}).status_code, 200)

    def test_client_errors_are_not_retried(self, sleep):
        with mock.patch.object(weather._session, "get", return_value=resp(400)) as get:
            self.assertEqual(weather._get_with_retry({}).status_code, 400)
        self.assertEqual(get.call_count, 1)


class DetourTests(SimpleTestCase):
    def test_impractical_detours_are_dropped(self):
        best, ok, silly = route(300, 60), route(320, 58, shift=0.5), route(450, 25, shift=1.0)
        a, b = Place(40, -90), Place(44, -90)
        with mock.patch.object(routing, "_is_new", return_value=True):
            out, warnings = routing._finish(a, b, [best, ok, silly], lambda pts, alt: [], [])
        self.assertEqual(len(out), 2)
        self.assertTrue(any("Only 2" in w for w in warnings))


class AdaptiveSpacingTests(SimpleTestCase):
    def test_long_trip_widens_interval(self):
        warnings = []
        iv = analysis.effective_interval([route(3300, 55, n=200)], 10, warnings)
        self.assertEqual(iv, 25)
        self.assertIn("widened from 10 to 25", warnings[0])

    def test_short_trip_keeps_requested_interval(self):
        warnings = []
        self.assertEqual(analysis.effective_interval([route(300, 55)], 10, warnings), 10)
        self.assertEqual(warnings, [])


def fake_weather(points, start, end):
    hours = int((end - start).total_seconds() // 3600) + 1
    return [weather.HourlySeries(start, (5.0,) * hours, (0.0,) * hours, (0.0,) * hours) for _ in points]


class OverweightTests(SimpleTestCase):
    def run_with(self, load):
        with mock.patch("trips.providers.routing.get_routes", lambda o, d, l=0.0: ([route(100, 55)], [], "truck")), \
             mock.patch("trips.providers.weather.fetch_hourly", fake_weather):
            return analysis.analyze(Place(40, -90), Place(41.4, -90), datetime(2026, 12, 2, tzinfo=timezone.utc), load, 25)

    def test_overweight_load_gets_warning(self):
        warnings = self.run_with(120_000).warnings
        self.assertTrue(any("federal limit" in w for w in warnings))

    def test_legal_load_has_no_weight_warning(self):
        self.assertFalse(any("federal limit" in w for w in self.run_with(40_000).warnings))


class ThrottleTests(SimpleTestCase):
    def test_geocode_is_rate_limited(self):
        from django.core.cache import cache
        cache.clear()
        client = APIClient()
        with mock.patch("trips.providers.geocoding.search", return_value=[]), \
             mock.patch("trips.api.throttles.GeocodeThrottle.get_rate", return_value="3/min"):
            codes = [client.get("/api/geocode?q=denver").status_code for _ in range(5)]
        cache.clear()
        self.assertEqual(codes, [200, 200, 200, 429, 429])
