import unittest

from drift_detector import DriftDetector
from drift_detector.sources import simulated_stream

COL = {"mean_shift": "trip_minutes", "variance_shift": "trip_minutes", "category_shift": "start_zone",
       "null_spike": "temperature_c", "schema_change": "distance_km"}


def run(scenario, seed=7, n=16000, drift_at=8000):
    det = DriftDetector()
    out = []
    for ev in simulated_stream(n, drift_at, scenario, seed):
        out += det.process(ev)
    return out


class TestDetector(unittest.TestCase):
    def test_no_drift_no_alerts(self):
        self.assertEqual(run("none"), [])

    def test_each_scenario(self):
        for sc, col in COL.items():
            with self.subTest(sc):
                al = run(sc)
                self.assertTrue(al)
                self.assertTrue(all(a.event_index > 8000 for a in al))   # nothing before the drift
                self.assertIn(col, {a.feature for a in al})

    def test_schema_alerts(self):
        got = {(a.feature, a.test) for a in run("schema_change")}
        self.assertIn(("distance_km", "schema_type_change"), got)
        self.assertIn(("app_version", "schema_new_field"), got)

    def test_cooldown(self):
        al = [a for a in run("category_shift") if a.test == "psi_chi2"]
        gaps = [b.event_index - a.event_index for a, b in zip(al, al[1:])]
        self.assertTrue(all(g >= 1000 for g in gaps))


if __name__ == "__main__":
    unittest.main()
