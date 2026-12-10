import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sonora.mapping import (
    BASE_MIDI,
    NoteMapper,
    midi_to_freq,
    normalize,
    percentile,
    scale_notes,
)


class TestScale(unittest.TestCase):
    def test_scale_starts_at_c4(self):
        self.assertEqual(scale_notes()[0], 60)

    def test_scale_is_pentatonic_major(self):
        self.assertEqual(scale_notes(octaves=1), [60, 62, 64, 67, 69, 72])

    def test_scale_has_sixteen_notes_over_three_octaves(self):
        self.assertEqual(len(scale_notes()), 16)

    def test_scale_is_strictly_ascending(self):
        notes = scale_notes()
        self.assertEqual(notes, sorted(set(notes)))

    def test_scale_top_note_is_c7(self):
        self.assertEqual(scale_notes()[-1], 96)


class TestFrequency(unittest.TestCase):
    def test_a4_is_440_hz(self):
        self.assertAlmostEqual(midi_to_freq(69), 440.0, places=6)

    def test_c4_frequency(self):
        self.assertAlmostEqual(midi_to_freq(60), 261.63, places=2)

    def test_octave_doubles_frequency(self):
        self.assertAlmostEqual(midi_to_freq(72), 2 * midi_to_freq(60), places=6)

    def test_higher_midi_means_higher_frequency(self):
        self.assertLess(midi_to_freq(60), midi_to_freq(61))


class TestPercentileAndNormalize(unittest.TestCase):
    def test_percentile_median(self):
        self.assertEqual(percentile([1, 2, 3, 4, 5], 50), 3)

    def test_percentile_bounds(self):
        self.assertEqual(percentile([10, 20, 30], 0), 10)
        self.assertEqual(percentile([10, 20, 30], 100), 30)

    def test_percentile_single_value(self):
        self.assertEqual(percentile([42.0], 98), 42.0)

    def test_percentile_rejects_empty(self):
        with self.assertRaises(ValueError):
            percentile([], 50)

    def test_normalize_clamps_below(self):
        self.assertEqual(normalize(0, 10, 20), 0.0)

    def test_normalize_clamps_above(self):
        self.assertEqual(normalize(99, 10, 20), 1.0)

    def test_normalize_midpoint(self):
        self.assertEqual(normalize(15, 10, 20), 0.5)


class TestNoteMapper(unittest.TestCase):
    def setUp(self):
        self.values = [float(v) for v in range(100, 201)]
        self.mapper = NoteMapper(self.values)

    def test_lowest_value_maps_to_base_note(self):
        self.assertEqual(self.mapper.to_midi(min(self.values)), BASE_MIDI)

    def test_highest_value_maps_to_top_note(self):
        self.assertEqual(self.mapper.to_midi(max(self.values)), scale_notes()[-1])

    def test_mapping_is_monotonic(self):
        midis = [self.mapper.to_midi(v) for v in self.values]
        self.assertEqual(midis, sorted(midis))

    def test_all_outputs_are_scale_notes(self):
        allowed = set(scale_notes())
        for v in self.values:
            self.assertIn(self.mapper.to_midi(v), allowed)

    def test_extreme_outlier_is_clamped_to_scale(self):
        self.assertEqual(self.mapper.to_midi(100000.0), scale_notes()[-1])
        self.assertEqual(self.mapper.to_midi(-100000.0), BASE_MIDI)

    def test_to_freq_matches_midi(self):
        self.assertAlmostEqual(
            self.mapper.to_freq(150.0), midi_to_freq(self.mapper.to_midi(150.0))
        )

    def test_mapper_rejects_empty_values(self):
        with self.assertRaises(ValueError):
            NoteMapper([])


if __name__ == "__main__":
    unittest.main()
