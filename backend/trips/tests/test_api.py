from datetime import datetime, timedelta, timezone
from unittest import mock

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from trips.domain import geometry as g
from trips.domain.models import RouteGeometry
from trips.providers.weather import HourlySeries

MI = g.METERS_PER_MILE
START = datetime(2026, 12, 2, 0, tzinfo=timezone.utc)


def route(miles, mph, lat_shift=0.0, n=61):
    coords = [(40 + i * (miles / 69.0) / (n - 1), -90.0 + lat_shift) for i in range(n)]
    return RouteGeometry(coords, g.cumulative([miles * MI / (n - 1)] * (n - 1)),
                         g.cumulative([(miles / mph) * 3600 / (n - 1)] * (n - 1)))


def fake_routes(origin, dest, load_lbs=0.0):
    # B is slower but we make A stormy via weather keyed on longitude
    return [route(120, 60, 0.0), route(130, 55, 1.0), route(150, 50, 2.0)], [], "truck"


def fake_weather(points, start, end):
    hours = int((end - start).total_seconds() // 3600) + 1
    out = []
    for lat, lon in points:
        wind = 50.0 if abs(lon - (-90.0)) < 0.5 else 5.0   # route 1 sits in a wind storm
        out.append(HourlySeries(start, (wind,) * hours, (0.0,) * hours, (0.0,) * hours))
    return out


BODY = {"origin": {"lat": 40, "lon": -90, "label": "A"}, "destination": {"lat": 41.7, "lon": -90, "label": "B"},
        "departure": "2026-12-02T00:00:00Z", "load_lbs": 35000, "interval_miles": 25}


@mock.patch("trips.providers.routing.get_routes", fake_routes)
@mock.patch("trips.providers.weather.fetch_hourly", fake_weather)
class AnalyzeApiTests(SimpleTestCase):
    def post(self, **over):
        return APIClient().post("/api/analyze", {**BODY, **over}, format="json")

    def test_happy_path_recommends_calm_route_and_explains(self):
        r = self.post()
        self.assertEqual(r.status_code, 200, r.data)
        d = r.data
        self.assertEqual(len(d["routes"]), 3)
        self.assertEqual(d["recommended_route_id"], "route-2")   # route 1 = wind 50 w/ 35k lb -> No Travel
        r1 = d["routes"][0]
        self.assertGreater(r1["summary"]["miles_by_level"]["No Travel"], 100)
        self.assertEqual(r1["checkpoints"][0]["level_name"], "No Travel")
        self.assertTrue(d["routes"][1]["reasons"])
        self.assertTrue(d["corridor_points"])
        self.assertEqual(d["routing_profile"], "truck")
        self.assertEqual(d["truck"]["gross_lbs"], 35000 + 33000)

    def test_light_load_makes_same_wind_only_severe(self):
        r = self.post(load_lbs=20000)
        self.assertEqual(r.data["routes"][0]["checkpoints"][0]["level_name"], "Severe")

    def test_checkpoint_spacing_follows_interval(self):
        r = self.post(interval_miles=50)
        miles = [c["mile"] for c in r.data["routes"][0]["checkpoints"]]
        self.assertEqual(miles, [0, 50, 100, 120])

    def test_rejects_bad_interval_and_negative_load(self):
        self.assertEqual(self.post(interval_miles=30).status_code, 400)
        self.assertEqual(self.post(load_lbs=-1).status_code, 400)

    def test_rejects_same_origin_destination(self):
        self.assertEqual(self.post(destination=BODY["origin"]).status_code, 400)

    def test_error_shape(self):
        r = self.post(load_lbs="heavy")
        self.assertEqual(r.status_code, 400)
        self.assertIn("error", r.data)


@mock.patch("trips.providers.weather.fetch_hourly", fake_weather)
class HeatmapApiTests(SimpleTestCase):
    def test_matrix_shape_and_values(self):
        r = APIClient().post("/api/heatmap", {
            "points": [[40, -90], [40, -85]], "start": "2026-12-02T00:20:00Z", "load_lbs": 20000}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["hours"], 49)
        self.assertEqual(r.data["start"], "2026-12-02T00:00:00Z")
        self.assertEqual(r.data["points"][0]["levels"], [3] * 49)  # wind 50, light load -> Severe
        self.assertEqual(r.data["points"][1]["levels"], [0] * 49)


class WeatherRangeTests(SimpleTestCase):
    def test_far_future_departure_is_422(self):
        from trips.providers import weather
        far = datetime.now(timezone.utc) + timedelta(days=40)
        with self.assertRaises(weather.ForecastRangeError):
            weather.check_range(far, far + timedelta(hours=5))
