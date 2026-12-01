import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import churn_summary  # noqa: E402
import generate_sample_data as gen  # noqa: E402


class GenerateSampleDataTest(unittest.TestCase):
    def test_same_seed_gives_same_data(self):
        self.assertEqual(gen.generate(200, seed=7), gen.generate(200, seed=7))

    def test_rows_are_valid(self):
        records = gen.generate(2000, seed=1)
        self.assertEqual(len({r["customer_id"] for r in records}), 2000)
        for row in records:
            self.assertEqual(list(row), gen.COLUMNS)
            self.assertEqual(row["monthly_fee"], gen.PLAN_FEES[row["plan"]])
            self.assertTrue(1 <= row["tenure_months"] <= 72)
            self.assertTrue(0 <= row["days_since_last_login"] <= 90)
            self.assertIn(row["churned"], (0, 1))

    def test_committed_csv_matches_generator(self):
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Path(tmp) / "fresh.csv"
            gen.write_csv(gen.generate(), fresh)
            self.assertEqual(fresh.read_bytes(), gen.DEFAULT_OUTPUT.read_bytes())


class ChurnSummaryTest(unittest.TestCase):
    def test_churn_by_group(self):
        rows = [
            {"plan": "Basic", "churned": "1"},
            {"plan": "Basic", "churned": "0"},
            {"plan": "Premium", "churned": "0"},
        ]
        stats = churn_summary.churn_by(rows, lambda r: r["plan"])
        self.assertEqual(stats, {"Basic": (2, 0.5), "Premium": (1, 0.0)})

    def test_band_edges(self):
        bands = churn_summary.BANDS["avg_weekly_watch_hours"]
        self.assertEqual(churn_summary.band_label(2.0, bands), "0-2")
        self.assertEqual(churn_summary.band_label(2.1, bands), "2-5")
        self.assertEqual(churn_summary.band_label(40.0, bands), "10+")


if __name__ == "__main__":
    unittest.main()
