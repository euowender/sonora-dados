# sonora-dados

Hear your data. sonora-dados turns a time series into music: each value
becomes a note on a pentatonic scale, and anomalies become dissonant
events you can hear before you see them.

The engine sonifies 365 days of daily sales. A rising trend sounds like a
rising melody, weekly seasonality becomes a repeating motif, and every
anomalous day breaks the harmony with a tritone accent. The same
detections that drive the audio are exported as JSON for the web player,
so what you hear and what you see always agree.

## How it works

### Dataset

`src/sonora/dataset.py` generates a deterministic synthetic series
(fixed seed): linear trend, weekly seasonality, a gentle monthly wave
and Gaussian noise. Twelve anomalies — alternating spikes and drops of
75 to 140 units — are planted at labelled, well-spread positions so
detection quality can be measured against ground truth.

### Mapping values to notes

`src/sonora/mapping.py` normalizes values robustly over the 2nd–98th
percentile range (so anomalies do not compress the rest of the series)
and quantizes them onto a C major pentatonic scale from C4 (MIDI 60)
across three octaves — 16 notes. Frequencies follow equal temperament,
`440 * 2 ** ((midi - 69) / 12)`. The pentatonic scale keeps every note
consonant with its neighbours, which reserves dissonance for anomalies.

### Anomaly detection

`src/sonora/detect.py` first removes the weekly seasonal component
(median seasonal offsets estimated on a detrended series), then scores
each point against the median of its neighbours with a robust
median/MAD z-score. Detections at |z| >= 3.5 are graded low, medium or
high severity, and precision/recall/F1 are measured against the planted
labels.

### Audio synthesis

`src/sonora/audio.py` renders mono 16-bit WAV at 22,050 Hz using only
the standard library. Each point becomes a 0.22 s sine note with an ADSR
envelope. Anomalous points add a second voice a tritone above the main
note plus a volume accent. The build emits the full year
(`web/data/sonora.wav`, 80.3 s) and a short preview
(`web/data/amostra.wav`, first 60 points, 13.2 s).

### Export contract

`src/sonora/export.py` writes `web/data/notes.json` for the frontend:

```json
{
  "meta": {"title": "Vendas diárias — 365 dias", "scale": "C major pentatonic",
           "base_midi": 60, "note_seconds": 0.22, "generated_by": "sonora-dados"},
  "points": [{"day": 1, "value": 218.85, "midi": 67, "freq": 392.0,
              "anomaly": false, "z": -0.89}],
  "stats": {"total": 365, "anomalies_planted": 12, "anomalies_detected": 12,
            "precision": 1.0, "recall": 1.0, "f1": 1.0,
            "value_min": 78.37, "value_max": 396.18}
}
```

## Measured results

On the fixed-seed dataset (365 points, 12 planted anomalies):

| Metric | Value |
| --- | --- |
| Precision | 1.00 |
| Recall | 1.00 |
| F1 | 1.00 |
| True positives | 12 |
| False positives | 0 |
| False negatives | 0 |
| Value range | 78.37 – 396.18 |

Full machine-readable results are written to `docs/metrics.json` on every
build. Detection is exact on this synthetic series because the planted
magnitudes are large relative to the noise; the test suite asserts
recall >= 0.9 rather than assuming perfection.

## Running

Requires Python 3.11+. No third-party packages.

```bash
PYTHONPATH=src python -m sonora build   # dataset -> notes.json + WAVs + metrics
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Tests

64 unit tests cover the dataset (determinism, spacing, spike/drop
balance), the mapping (monotonicity, scale bounds, exact frequencies,
clamping), detection (recall on planted labels, severity grading, edge
cases such as constant series), audio (WAV header, duration, anomaly
accent) and the export contract (exact keys, types and counts).

## Project structure

```
src/sonora/
  dataset.py   deterministic labelled series
  mapping.py   value -> pentatonic note / frequency
  detect.py    deseasonalize + robust z-score detection + metrics
  audio.py     WAV synthesis with dissonant anomaly voice
  export.py    notes.json contract for the frontend
  __main__.py  `python -m sonora build` CLI
tests/         unittest suite (64 tests)
web/data/      generated notes.json, sonora.wav, amostra.wav
docs/          metrics.json from the latest build
```
