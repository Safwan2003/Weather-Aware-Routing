from django.test import SimpleTestCase

from trips.domain.recommend import Candidate, explain, rank, summarize
from trips.domain.models import Checkpoint, RouteSummary
from trips.domain.risk import Level
from datetime import datetime, timezone

ETA = datetime(2026, 12, 2, tzinfo=timezone.utc)


def cand(rid, duration, **miles):
    by = {lv: 0.0 for lv in Level}
    total = 0
    for name, m in miles.items():
        by[Level[name.upper()]] = m
        total += m
    avg = sum(int(lv) * m for lv, m in by.items()) / total if total else 0
    return Candidate(rid, RouteSummary(by, avg), duration)


class RankTests(SimpleTestCase):
    def test_fewest_severe_beats_everything_else(self):
        a = cand("a", 1000, low=100, severe=10)
        b = cand("b", 9000, low=100, high=90, moderate=10)
        self.assertEqual(rank([a, b])[0].route_id, "b")

    def test_high_miles_second(self):
        a = cand("a", 1000, high=30, low=70)
        b = cand("b", 5000, high=10, moderate=90)
        self.assertEqual(rank([a, b])[0].route_id, "b")

    def test_average_risk_third(self):
        a = cand("a", 1000, moderate=80, low=20)
        b = cand("b", 5000, moderate=20, low=80)
        self.assertEqual(rank([a, b])[0].route_id, "b")

    def test_time_breaks_final_tie(self):
        a = cand("a", 5000, low=100)
        b = cand("b", 4000, low=100)
        self.assertEqual(rank([a, b])[0].route_id, "b")

    def test_no_travel_is_a_hard_blocker(self):
        a = cand("a", 1000, no_travel=5, low=95)
        b = cand("b", 9000, severe=40, low=60)
        self.assertEqual(rank([a, b])[0].route_id, "b")

    def test_explain_names_deciding_criterion(self):
        a = cand("a", 5000, low=100)
        b = cand("b", 4000, severe=12, low=88)
        best, *rest = rank([a, b])
        text = explain(best, rest, {"a": "Route A", "b": "Route B"})[0]
        self.assertIn("severe miles", text)
        self.assertIn("Route B", text)


class SummaryTests(SimpleTestCase):
    def test_miles_and_weighted_average(self):
        def cp(i, level, seg):
            return Checkpoint(i, i * 10, 0, 0, ETA, segment_miles=seg, level=level)
        s = summarize([cp(0, Level.LOW, 10), cp(1, Level.SEVERE, 10), cp(2, Level.HIGH, 20), cp(3, Level.LOW, 0)])
        self.assertEqual(s.miles(Level.SEVERE), 10)
        self.assertEqual(s.miles(Level.HIGH), 20)
        self.assertAlmostEqual(s.avg_risk, (0 * 10 + 3 * 10 + 2 * 20) / 40)
