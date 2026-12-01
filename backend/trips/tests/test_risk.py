from django.test import SimpleTestCase

from trips.domain.risk import Level, assess, classify_rain, classify_snow, classify_wind

L, M, H, S, N = Level.LOW, Level.MODERATE, Level.HIGH, Level.SEVERE, Level.NO_TRAVEL


class ThresholdTests(SimpleTestCase):
    def test_wind_edges(self):
        cases = [(0, L), (24.9, L), (25, M), (34.9, M), (35, H), (44.9, H),
                 (45, S), (54.9, S), (55, N), (80, N)]
        for v, want in cases:
            self.assertEqual(classify_wind(v), want, f"wind {v}")

    def test_rain_edges(self):
        cases = [(0, L), (0.09, L), (0.10, M), (0.249, M), (0.25, H), (0.499, H),
                 (0.50, S), (1.00, S), (1.001, N), (3, N)]
        for v, want in cases:
            self.assertEqual(classify_rain(v), want, f"rain {v}")

    def test_snow_edges(self):
        cases = [(0, L), (0.49, L), (0.5, M), (0.99, M), (1.0, H), (1.99, H),
                 (2.0, S), (3.0, S), (3.01, N)]
        for v, want in cases:
            self.assertEqual(classify_snow(v), want, f"snow {v}")


class AssessTests(SimpleTestCase):
    def test_worst_condition_wins(self):
        a = assess(wind_mph=10, rain_in_hr=0.3, snow_in_hr=0.6, load_lbs=10_000)
        self.assertEqual(a.level, H)
        self.assertIn("Rain High", a.drivers)

    def test_calm_is_low_with_no_drivers(self):
        a = assess(5, 0, 0, 80_000)
        self.assertEqual((a.level, a.drivers), (L, ()))

    def test_wind_55_is_no_travel_for_any_load(self):
        self.assertEqual(assess(55, 0, 0, 0).level, N)
        self.assertEqual(assess(60, 0, 0, 5_000).level, N)

    def test_wind_45_54_heavy_load_is_no_travel(self):
        self.assertEqual(assess(50, 0, 0, 30_001).level, N)
        self.assertEqual(assess(45, 0, 0, 80_000).level, N)

    def test_wind_45_54_at_30000_stays_severe(self):
        self.assertEqual(assess(50, 0, 0, 30_000).level, S)   # rule says ">30,000"
        self.assertEqual(assess(50, 0, 0, 12_000).level, S)

    def test_wind_35_44_over_40000_is_severe(self):
        self.assertEqual(assess(40, 0, 0, 40_001).level, S)
        self.assertEqual(assess(35, 0, 0, 60_000).level, S)

    def test_wind_35_44_at_or_below_40000_stays_high(self):
        self.assertEqual(assess(40, 0, 0, 40_000).level, H)
        self.assertEqual(assess(40, 0, 0, 20_000).level, H)

    def test_load_rule_never_reduces_level(self):
        # heavy rain (No Travel) must stay No Travel even with the wind-35 load rule
        self.assertEqual(assess(40, 1.5, 0, 50_000).level, N)

    def test_load_has_no_effect_below_wind_35(self):
        self.assertEqual(assess(30, 0, 0, 80_000).level, M)
