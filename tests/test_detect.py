import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sonora import detect as detect_module
from sonora.dataset import generate_series


class TestDetectionOnPlantedData(unittest.TestCase):
    def setUp(self):
        self.series = generate_series()
        self.values = [p.value for p in self.series]
        self.planted = {i for i, p in enumerate(self.series) if p.planted_anomaly}
        self.detections = detect_module.detect(self.values)
        self.detected = {d.index for d in self.detections}
        self.metrics = detect_module.evaluate(self.detected, self.planted)

    def test_recall_at_least_90_percent(self):
        self.assertGreaterEqual(self.metrics.recall, 0.9)

    def test_precision_is_reported_and_reasonable(self):
        self.assertGreaterEqual(self.metrics.precision, 0.5)
        self.assertLessEqual(self.metrics.precision, 1.0)

    def test_f1_consistent_with_precision_recall(self):
        p, r = self.metrics.precision, self.metrics.recall
        expected = round(2 * p * r / (p + r), 4) if (p + r) else 0.0
        self.assertAlmostEqual(self.metrics.f1, expected, places=3)

    def test_confusion_counts_add_up(self):
        self.assertEqual(
            self.metrics.true_positives + self.metrics.false_negatives,
            len(self.planted),
        )
        self.assertEqual(
            self.metrics.true_positives + self.metrics.false_positives,
            len(self.detected),
        )

    def test_detections_have_valid_severity(self):
        for d in self.detections:
            self.assertIn(d.severity, {"low", "medium", "high"})

    def test_detection_z_meets_threshold(self):
        for d in self.detections:
            self.assertGreaterEqual(abs(d.z), detect_module.Z_THRESHOLD)


class TestDetectionUnits(unittest.TestCase):
    def test_flat_series_has_no_detections(self):
        self.assertEqual(detect_module.detect([100.0] * 60), [])

    def test_obvious_spike_is_detected(self):
        values = [100.0] * 60
        values[30] = 400.0
        detected = {d.index for d in detect_module.detect(values)}
        self.assertIn(30, detected)

    def test_obvious_drop_is_detected(self):
        values = [100.0] * 60
        values[30] = 5.0
        detected = {d.index for d in detect_module.detect(values)}
        self.assertIn(30, detected)

    def test_spike_has_high_severity(self):
        values = [100.0 + (i % 3) for i in range(60)]
        values[30] = 500.0
        by_index = {d.index: d for d in detect_module.detect(values)}
        self.assertEqual(by_index[30].severity, "high")

    def test_residuals_length_matches_input(self):
        values = [float(i) for i in range(50)]
        self.assertEqual(len(detect_module.residuals(values)), 50)

    def test_robust_zscores_length_matches_input(self):
        values = [float(i * 2 % 17) for i in range(50)]
        self.assertEqual(len(detect_module.robust_zscores(values)), 50)

    def test_evaluate_perfect_score(self):
        metrics = detect_module.evaluate({1, 2, 3}, {1, 2, 3})
        self.assertEqual((metrics.precision, metrics.recall, metrics.f1), (1.0, 1.0, 1.0))

    def test_evaluate_no_detections(self):
        metrics = detect_module.evaluate(set(), {1, 2})
        self.assertEqual(metrics.recall, 0.0)
        self.assertEqual(metrics.false_negatives, 2)


if __name__ == "__main__":
    unittest.main()
