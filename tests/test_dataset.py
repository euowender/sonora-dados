import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sonora.dataset import DAYS, PLANTED_ANOMALIES, generate_series


class TestDataset(unittest.TestCase):
    def setUp(self):
        self.series = generate_series()

    def test_has_365_points(self):
        self.assertEqual(len(self.series), DAYS)

    def test_days_are_one_based_and_sequential(self):
        self.assertEqual([p.day for p in self.series], list(range(1, DAYS + 1)))

    def test_twelve_planted_anomalies(self):
        planted = [p for p in self.series if p.planted_anomaly]
        self.assertEqual(len(planted), PLANTED_ANOMALIES)

    def test_deterministic_for_same_seed(self):
        again = generate_series()
        self.assertEqual(
            [(p.value, p.planted_anomaly) for p in self.series],
            [(p.value, p.planted_anomaly) for p in again],
        )

    def test_different_seed_changes_series(self):
        other = generate_series(seed=7)
        self.assertNotEqual(
            [p.value for p in self.series], [p.value for p in other]
        )

    def test_anomalies_are_spread_out(self):
        days = [p.day for p in self.series if p.planted_anomaly]
        gaps = [b - a for a, b in zip(days, days[1:])]
        self.assertTrue(all(gap >= 14 for gap in gaps))

    def test_values_are_positive(self):
        self.assertTrue(all(p.value > 0 for p in self.series))

    def test_has_both_spikes_and_drops(self):
        values = [p.value for p in self.series]
        planted_days = [p.day - 1 for p in self.series if p.planted_anomaly]
        spikes = drops = 0
        for i in planted_days:
            neighbours = values[max(0, i - 3):i] + values[i + 1:i + 4]
            local = sum(neighbours) / len(neighbours)
            if values[i] > local:
                spikes += 1
            else:
                drops += 1
        self.assertGreater(spikes, 0)
        self.assertGreater(drops, 0)


if __name__ == "__main__":
    unittest.main()
