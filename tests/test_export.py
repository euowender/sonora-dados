import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sonora.dataset import generate_series
from sonora.export import build_payload, write_notes_json
from sonora.mapping import scale_notes


class TestExportContract(unittest.TestCase):
    def setUp(self):
        self.points = generate_series()
        self.payload, self.metrics = build_payload(self.points)

    def test_top_level_keys(self):
        self.assertEqual(set(self.payload.keys()), {"meta", "points", "stats"})

    def test_meta_keys_and_values(self):
        meta = self.payload["meta"]
        self.assertEqual(
            set(meta.keys()),
            {"title", "scale", "base_midi", "note_seconds", "generated_by"},
        )
        self.assertEqual(meta["title"], "Vendas diárias — 365 dias")
        self.assertEqual(meta["scale"], "C major pentatonic")
        self.assertEqual(meta["base_midi"], 60)
        self.assertEqual(meta["note_seconds"], 0.22)
        self.assertEqual(meta["generated_by"], "sonora-dados")

    def test_points_count_and_days(self):
        points = self.payload["points"]
        self.assertEqual(len(points), 365)
        self.assertEqual(points[0]["day"], 1)
        self.assertEqual(points[-1]["day"], 365)

    def test_point_keys_and_types(self):
        for point in self.payload["points"][:5]:
            self.assertEqual(
                set(point.keys()), {"day", "value", "midi", "freq", "anomaly", "z"}
            )
            self.assertIsInstance(point["day"], int)
            self.assertIsInstance(point["value"], float)
            self.assertIsInstance(point["midi"], int)
            self.assertIsInstance(point["freq"], float)
            self.assertIsInstance(point["anomaly"], bool)
            self.assertIsInstance(point["z"], float)

    def test_all_midis_are_scale_notes(self):
        allowed = set(scale_notes())
        for point in self.payload["points"]:
            self.assertIn(point["midi"], allowed)

    def test_freq_matches_midi(self):
        for point in self.payload["points"][:20]:
            expected = 440.0 * (2.0 ** ((point["midi"] - 69) / 12.0))
            self.assertAlmostEqual(point["freq"], round(expected, 2), places=2)

    def test_anomaly_flags_match_detected_count(self):
        flagged = sum(1 for p in self.payload["points"] if p["anomaly"])
        self.assertEqual(flagged, self.payload["stats"]["anomalies_detected"])

    def test_stats_keys_and_values(self):
        stats = self.payload["stats"]
        self.assertEqual(
            set(stats.keys()),
            {
                "total",
                "anomalies_planted",
                "anomalies_detected",
                "precision",
                "recall",
                "f1",
                "value_min",
                "value_max",
            },
        )
        self.assertEqual(stats["total"], 365)
        self.assertEqual(stats["anomalies_planted"], 12)
        values = [p.value for p in self.points]
        self.assertEqual(stats["value_min"], min(values))
        self.assertEqual(stats["value_max"], max(values))

    def test_stats_metrics_match_evaluation(self):
        stats = self.payload["stats"]
        self.assertEqual(stats["precision"], self.metrics.precision)
        self.assertEqual(stats["recall"], self.metrics.recall)
        self.assertEqual(stats["f1"], self.metrics.f1)

    def test_written_json_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notes.json"
            write_notes_json(path, self.points)
            loaded = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(loaded["meta"]["title"], "Vendas diárias — 365 dias")
        self.assertEqual(len(loaded["points"]), 365)


if __name__ == "__main__":
    unittest.main()
