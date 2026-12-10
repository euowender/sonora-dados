"""WAV synthesis for the sonified series (standard library only).

Every data point becomes one sine note with a simple ADSR envelope.
Anomalous points get a second, dissonant voice a tritone above the main
note plus a volume accent, so they stand out by ear the same way they
stand out in the data.
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from .mapping import midi_to_freq

SAMPLE_RATE = 22050
NOTE_SECONDS = 0.22
TRITONE_SEMITONES = 6
MAX_AMPLITUDE = 32767


def _envelope(position: int, total: int) -> float:
    """Simple ADSR: 10% attack, decay to 0.7 sustain, 20% release."""
    if total <= 1:
        return 1.0
    attack = max(1, int(total * 0.10))
    release = max(1, int(total * 0.20))
    if position < attack:
        return position / attack
    if position >= total - release:
        return 0.7 * (total - position) / release
    decay_end = attack + int(total * 0.15)
    if position < decay_end:
        progress = (position - attack) / max(1, decay_end - attack)
        return 1.0 - 0.3 * progress
    return 0.7


def render_note(midi: int, anomaly: bool, sample_rate: int = SAMPLE_RATE,
                note_seconds: float = NOTE_SECONDS) -> list[int]:
    """Render one note as 16-bit PCM samples."""
    total = int(sample_rate * note_seconds)
    freq = midi_to_freq(midi)
    tritone_freq = midi_to_freq(midi + TRITONE_SEMITONES)
    gain = 1.0 if anomaly else 0.75
    samples: list[int] = []
    for i in range(total):
        t = i / sample_rate
        env = _envelope(i, total)
        signal = math.sin(2 * math.pi * freq * t)
        if anomaly:
            signal = 0.85 * signal + 0.6 * math.sin(2 * math.pi * tritone_freq * t)
        value = int(MAX_AMPLITUDE * gain * env * signal)
        samples.append(max(-MAX_AMPLITUDE, min(MAX_AMPLITUDE, value)))
    return samples


def write_wav(path: Path, notes: list[tuple[int, bool]],
              sample_rate: int = SAMPLE_RATE,
              note_seconds: float = NOTE_SECONDS) -> float:
    """Write ``notes`` [(midi, anomaly), ...] to a mono 16-bit WAV.

    Returns the duration in seconds.
    """
    frames = bytearray()
    for midi, anomaly in notes:
        for sample in render_note(midi, anomaly, sample_rate, note_seconds):
            frames += struct.pack("<h", sample)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(bytes(frames))
    return len(notes) * note_seconds
