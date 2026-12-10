"""Value-to-note mapping for data sonification.

Values are normalized robustly (2nd-98th percentile range, so planted
anomalies do not compress the rest of the series) and quantized onto a
C major pentatonic scale starting at C4 (MIDI 60). Higher values sound
higher; the pentatonic scale keeps every note consonant with its
neighbours, so the melody stays musical while anomalies are made
dissonant on purpose by the audio layer.
"""

from __future__ import annotations

BASE_MIDI = 60  # C4
SCALE_NAME = "C major pentatonic"
PENTATONIC_INTERVALS = (0, 2, 4, 7, 9)  # C D E G A
OCTAVES = 3
LOW_PERCENTILE = 2.0
HIGH_PERCENTILE = 98.0


def scale_notes(base_midi: int = BASE_MIDI, octaves: int = OCTAVES) -> list[int]:
    """Return the MIDI notes of the pentatonic scale, ascending."""
    notes: list[int] = []
    for octave in range(octaves):
        for interval in PENTATONIC_INTERVALS:
            notes.append(base_midi + octave * 12 + interval)
    notes.append(base_midi + octaves * 12)  # closing tonic
    return notes


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolated percentile of a non-empty list."""
    if not values:
        raise ValueError("percentile requires at least one value")
    if not 0.0 <= pct <= 100.0:
        raise ValueError("pct must be between 0 and 100")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (pct / 100.0) * (len(ordered) - 1)
    lower = int(rank)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = rank - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def normalize(value: float, low: float, high: float) -> float:
    """Map ``value`` into [0, 1] given the robust range, clamped."""
    if high <= low:
        return 0.5
    ratio = (value - low) / (high - low)
    return max(0.0, min(1.0, ratio))


def midi_to_freq(midi: int) -> float:
    """Equal-temperament frequency for a MIDI note number."""
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


class NoteMapper:
    """Quantizes values onto the pentatonic scale using robust bounds
    fitted from a reference series."""

    def __init__(
        self,
        values: list[float],
        base_midi: int = BASE_MIDI,
        octaves: int = OCTAVES,
    ) -> None:
        if not values:
            raise ValueError("NoteMapper requires at least one value")
        self.base_midi = base_midi
        self.notes = scale_notes(base_midi, octaves)
        self.low = percentile(values, LOW_PERCENTILE)
        self.high = percentile(values, HIGH_PERCENTILE)

    def to_midi(self, value: float) -> int:
        ratio = normalize(value, self.low, self.high)
        index = round(ratio * (len(self.notes) - 1))
        return self.notes[index]

    def to_freq(self, value: float) -> float:
        return midi_to_freq(self.to_midi(value))
