import sys
import tempfile
import unittest
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sonora.audio import NOTE_SECONDS, SAMPLE_RATE, render_note, write_wav


class TestRenderNote(unittest.TestCase):
    def test_note_sample_count(self):
        samples = render_note(60, anomaly=False)
        self.assertEqual(len(samples), int(SAMPLE_RATE * NOTE_SECONDS))

    def test_samples_within_16bit_range(self):
        for anomaly in (False, True):
            samples = render_note(72, anomaly=anomaly)
            self.assertTrue(all(-32767 <= s <= 32767 for s in samples))

    def test_note_is_not_silent(self):
        samples = render_note(64, anomaly=False)
        self.assertGreater(max(abs(s) for s in samples), 1000)

    def test_anomaly_note_differs_from_normal(self):
        normal = render_note(64, anomaly=False)
        anomaly = render_note(64, anomaly=True)
        self.assertNotEqual(normal, anomaly)

    def test_anomaly_note_is_louder_on_average(self):
        normal = render_note(64, anomaly=False)
        anomaly = render_note(64, anomaly=True)
        avg = lambda xs: sum(abs(x) for x in xs) / len(xs)
        self.assertGreater(avg(anomaly), avg(normal))

    def test_envelope_starts_quiet(self):
        samples = render_note(60, anomaly=False)
        self.assertLess(abs(samples[0]), abs(samples[len(samples) // 2]))


class TestWriteWav(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.wav"

    def tearDown(self):
        self.tmp.cleanup()

    def test_wav_header_is_mono_16bit(self):
        write_wav(self.path, [(60, False), (64, True)])
        with wave.open(str(self.path), "rb") as wav:
            self.assertEqual(wav.getnchannels(), 1)
            self.assertEqual(wav.getsampwidth(), 2)
            self.assertEqual(wav.getframerate(), SAMPLE_RATE)

    def test_wav_duration_matches_note_count(self):
        seconds = write_wav(self.path, [(60, False)] * 10)
        self.assertAlmostEqual(seconds, 10 * NOTE_SECONDS, places=6)
        with wave.open(str(self.path), "rb") as wav:
            frames = wav.getnframes()
        self.assertAlmostEqual(frames / SAMPLE_RATE, 10 * NOTE_SECONDS, places=2)

    def test_sample_wav_is_shorter_than_full(self):
        full = Path(self.tmp.name) / "full.wav"
        sample = Path(self.tmp.name) / "sample.wav"
        notes = [(60 + (i % 5), i % 17 == 0) for i in range(365)]
        write_wav(full, notes)
        write_wav(sample, notes[:60])
        self.assertLess(sample.stat().st_size, full.stat().st_size)


if __name__ == "__main__":
    unittest.main()
