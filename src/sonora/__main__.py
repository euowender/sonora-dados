"""CLI: ``python -m sonora build`` runs the full pipeline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .audio import write_wav
from .dataset import generate_series
from .export import write_notes_json

SAMPLE_POINTS = 60


def project_root() -> Path:
    # src/sonora/__main__.py -> project root is two levels up from src/
    return Path(__file__).resolve().parents[2]


def build(root: Path) -> dict:
    points = generate_series()
    data_dir = root / "web" / "data"

    payload, metrics = write_notes_json(data_dir / "notes.json", points)

    notes = [(p["midi"], p["anomaly"]) for p in payload["points"]]
    full_seconds = write_wav(data_dir / "sonora.wav", notes)
    sample_seconds = write_wav(data_dir / "amostra.wav", notes[:SAMPLE_POINTS])

    report = {
        "points": len(points),
        "anomalies_planted": payload["stats"]["anomalies_planted"],
        "anomalies_detected": payload["stats"]["anomalies_detected"],
        "precision": metrics.precision,
        "recall": metrics.recall,
        "f1": metrics.f1,
        "true_positives": metrics.true_positives,
        "false_positives": metrics.false_positives,
        "false_negatives": metrics.false_negatives,
        "value_min": payload["stats"]["value_min"],
        "value_max": payload["stats"]["value_max"],
        "audio": {
            "sonora_wav_seconds": round(full_seconds, 2),
            "sonora_wav_bytes": (data_dir / "sonora.wav").stat().st_size,
            "amostra_wav_seconds": round(sample_seconds, 2),
            "amostra_wav_bytes": (data_dir / "amostra.wav").stat().st_size,
        },
    }
    docs_dir = root / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "metrics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sonora")
    subparsers = parser.add_subparsers(dest="command", required=True)
    build_parser = subparsers.add_parser("build", help="generate dataset, notes.json and WAVs")
    build_parser.add_argument("--root", type=Path, default=None,
                              help="project root (defaults to the repository root)")
    args = parser.parse_args(argv)

    if args.command == "build":
        report = build(args.root or project_root())
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
