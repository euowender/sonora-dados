"""Export of the notes.json contract consumed by the frontend.

Contract (exact keys):
{
  "meta":  {"title", "scale", "base_midi", "note_seconds", "generated_by"},
  "points": [{"day", "value", "midi", "freq", "anomaly", "z"}, ...],
  "stats": {"total", "anomalies_planted", "anomalies_detected",
            "precision", "recall", "f1", "value_min", "value_max"}
}
"""

from __future__ import annotations

import json
from pathlib import Path

from . import detect as detect_module
from .audio import NOTE_SECONDS
from .dataset import DataPoint
from .mapping import BASE_MIDI, SCALE_NAME, NoteMapper, midi_to_freq

TITLE = "Vendas diárias — 365 dias"
GENERATED_BY = "sonora-dados"


def build_payload(points: list[DataPoint]) -> tuple[dict, detect_module.Metrics]:
    """Build the notes.json payload and the detection metrics."""
    values = [p.value for p in points]
    mapper = NoteMapper(values)
    scores = detect_module.robust_zscores(values)
    detections = detect_module.detect(values)
    detected_indices = {d.index for d in detections}
    planted_indices = {i for i, p in enumerate(points) if p.planted_anomaly}
    metrics = detect_module.evaluate(detected_indices, planted_indices)

    payload = {
        "meta": {
            "title": TITLE,
            "scale": SCALE_NAME,
            "base_midi": BASE_MIDI,
            "note_seconds": NOTE_SECONDS,
            "generated_by": GENERATED_BY,
        },
        "points": [
            {
                "day": point.day,
                "value": point.value,
                "midi": mapper.to_midi(point.value),
                "freq": round(midi_to_freq(mapper.to_midi(point.value)), 2),
                "anomaly": i in detected_indices,
                "z": round(scores[i], 2),
            }
            for i, point in enumerate(points)
        ],
        "stats": {
            "total": len(points),
            "anomalies_planted": len(planted_indices),
            "anomalies_detected": len(detected_indices),
            "precision": metrics.precision,
            "recall": metrics.recall,
            "f1": metrics.f1,
            "value_min": min(values),
            "value_max": max(values),
        },
    }
    return payload, metrics


def write_notes_json(path: Path, points: list[DataPoint]) -> tuple[dict, detect_module.Metrics]:
    payload, metrics = build_payload(points)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload, metrics
