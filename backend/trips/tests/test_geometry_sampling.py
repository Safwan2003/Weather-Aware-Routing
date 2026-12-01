from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from trips.domain import geometry as g
from trips.domain.models import RouteGeometry
from trips.domain.sampling import build_checkpoints, checkpoint_miles, nearest_hour_utc

MI = g.METERS_PER_MILE


def straight_route(miles=100.0, mph=50.0, n=101):
    """A route due north, `n` vertices, constant speed."""
    coords = [(40 + i * (miles / 69.0) / (n - 1), -90.0) for i in range(n)]
    d = [miles * MI / (n - 1)] * (n - 1)
    t = [(miles / mph) * 3600 / (n - 1)] * (n - 1)
    return RouteGeometry(coords, g.cumulative(d), g.cumulative(t))


class GeometryTests(SimpleTestCase):
    def test_haversine_one_degree_latitude(self):
        self.assertAlmostEqual(g.haversine_m((0, 0), (1, 0)) / 1000, 111.19, delta=0.1)

    def test_interpolate_clamps_and_midpoints(self):
        cum = [0, 10, 30]
        self.assertEqual(g.interpolate_at(cum, -5), (0, 0.0))
        self.assertEqual(g.interpolate_at(cum, 99), (1, 1.0))
        self.assertEqual(g.interpolate_at(cum, 20), (1, 0.5))

    def test_simplify_keeps_endpoints_and_corners(self):
        pts = [(0, 0), (0, 1), (0, 2), (1, 2)]
        self.assertEqual(g.simplify(pts, 0.01), [(0, 0), (0, 2), (1, 2)])

    def test_offset_point_is_perpendicular(self):
        p = g.offset_point((0, 0), (0, 10), 0.5, 0.1)   # heading east, left = north
        self.assertAlmostEqual(p[1], 5.0, places=6)
        self.assertGreater(p[0], 0)

    def test_similarity_identical_is_zero(self):
        r = straight_route()
        self.assertAlmostEqual(g.path_similarity_m(r.coords, r.coords), 0.0)


class SamplingTests(SimpleTestCase):
    def test_checkpoint_miles_includes_start_and_destination(self):
        self.assertEqual(checkpoint_miles(100, 25), [0, 25, 50, 75, 100])
        self.assertEqual(checkpoint_miles(102, 25), [0, 25, 50, 75, 100, 102])
        self.assertEqual(checkpoint_miles(5, 10), [0, 5])

    def test_eta_uses_cumulative_time(self):
        dep = datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc)
        cps = build_checkpoints(straight_route(100, 50), dep, 25)
        self.assertEqual([c.mile for c in cps], [0, 25, 50, 75, 100])
        self.assertEqual(cps[0].eta, dep)
        self.assertAlmostEqual((cps[2].eta - dep).total_seconds(), 3600, delta=1)
        self.assertEqual(cps[-1].eta, dep + timedelta(hours=2))

    def test_etas_are_monotonic_and_segment_miles_sum_to_total(self):
        dep = datetime(2026, 12, 2, tzinfo=timezone.utc)
        cps = build_checkpoints(straight_route(137, 55), dep, 10)
        self.assertEqual([c.eta for c in cps], sorted(c.eta for c in cps))
        self.assertAlmostEqual(sum(c.segment_miles for c in cps), 137, places=1)
        self.assertEqual(cps[-1].segment_miles, 0)

    def test_variable_speed_changes_eta(self):
        r = straight_route(100, 50)
        # second half twice as slow
        times = r.cum_time_s[:]
        for i in range(51, 101):
            times[i] = times[50] + (r.cum_time_s[i] - r.cum_time_s[50]) * 2
        slow = RouteGeometry(r.coords, r.cum_dist_m, times)
        dep = datetime(2026, 12, 2, tzinfo=timezone.utc)
        cps = build_checkpoints(slow, dep, 25)
        self.assertAlmostEqual((cps[2].eta - dep).total_seconds(), 3600, delta=1)
        self.assertAlmostEqual((cps[4].eta - dep).total_seconds(), 3 * 3600, delta=1)

    def test_nearest_hour_rounding(self):
        t = datetime(2026, 12, 2, 8, 29, tzinfo=timezone.utc)
        self.assertEqual(nearest_hour_utc(t).hour, 8)
        self.assertEqual(nearest_hour_utc(t + timedelta(minutes=1)).hour, 9)
        # non-UTC input is normalised
        tz = timezone(timedelta(hours=-6))
        self.assertEqual(nearest_hour_utc(datetime(2026, 12, 2, 8, 0, tzinfo=tz)).hour, 14)


def encode_polyline6(coords):
    out, plat, plon = [], 0, 0
    for lat, lon in coords:
        for cur, prev in ((round(lat * 1e6), plat), (round(lon * 1e6), plon)):
            d = cur - prev
            d = ~(d << 1) if d < 0 else d << 1
            while d >= 0x20:
                out.append(chr((0x20 | (d & 0x1F)) + 63))
                d >>= 5
            out.append(chr(d + 63))
        plat, plon = round(lat * 1e6), round(lon * 1e6)
    return "".join(out)


class ValhallaParsingTests(SimpleTestCase):
    PTS = [(41.0, -87.0), (41.1, -87.1), (41.2, -87.2), (41.3, -87.3)]

    def test_polyline6_roundtrip(self):
        from trips.providers.routing import decode_polyline6
        for got, want in zip(decode_polyline6(encode_polyline6(self.PTS)), self.PTS):
            self.assertAlmostEqual(got[0], want[0], places=6)
            self.assertAlmostEqual(got[1], want[1], places=6)

    def test_trip_time_is_spread_over_maneuvers(self):
        from trips.providers.routing import _parse_valhalla_trip
        trip = {"legs": [{"shape": encode_polyline6(self.PTS), "maneuvers": [
            {"begin_shape_index": 0, "end_shape_index": 1, "time": 100},
            {"begin_shape_index": 1, "end_shape_index": 3, "time": 300}]}]}
        r = _parse_valhalla_trip(trip)
        self.assertAlmostEqual(r.duration_s, 400)
        self.assertAlmostEqual(r.cum_time_s[1], 100)
        self.assertAlmostEqual(r.cum_time_s[2], 250, delta=1)   # halfway through the 2nd maneuver
        self.assertEqual(len(r.cum_dist_m), len(r.coords))
