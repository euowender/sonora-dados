"""Anomaly detection with a robust z-score over local residuals.

Each point is compared with the median of a centred window that excludes
the point itself, which absorbs trend and weekly seasonality. The
residuals are scored with a median/MAD robust z-score, so the planted
anomalies cannot inflate the scale estimate the way a plain standard
deviation would.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass

WINDOW = 15  # centred window size (the centre point is excluded)
Z_THRESHOLD = 3.5
SEASONAL_PERIOD = 7  # weekly seasonality of the daily series


@dataclass(frozen=True)
class Detection:
    index: int  # 0-based position in the series
    z: float
    severity: str  # "low" | "medium" | "high"


@dataclass(frozen=True)
class Metrics:
    precision: float
    recall: float
    f1: float
    true_positives: int
    false_positives: int
    false_negatives: int


def _local_median(values: list[float], index: int, window: int) -> float:
    half = window // 2
    start = max(0, index - half)
    end = min(len(values), index + half + 1)
    neighbours = [values[i] for i in range(start, end) if i != index]
    return statistics.median(neighbours)


def _seasonal_components(values: list[float], period: int = SEASONAL_PERIOD) -> list[float]:
    """Median seasonal offset per phase, estimated on a detrended series.

    Detrending uses a centred moving average of one period; each phase's
    component is the median of its detrended values, which stays robust
    even with planted anomalies in the series.
    """
    n = len(values)
    if n < 2 * period:
        return [0.0] * period
    half = period // 2
    detrended: list[float | None] = []
    for i in range(n):
        start = max(0, i - half)
        end = min(n, i + half + 1)
        window = values[start:end]
        detrended.append(values[i] - sum(window) / len(window))
    components: list[float] = []
    for phase in range(period):
        phase_values = [detrended[i] for i in range(phase, n, period)]
        components.append(statistics.median(phase_values))
    centre = statistics.median(components)
    return [c - centre for c in components]


def deseasonalize(values: list[float], period: int = SEASONAL_PERIOD) -> list[float]:
    """Remove the weekly seasonal component from the series."""
    components = _seasonal_components(values, period)
    return [value - components[i % period] for i, value in enumerate(values)]


def residuals(values: list[float], window: int = WINDOW) -> list[float]:
    """Deseasonalized value minus the median of its neighbours."""
    adjusted = deseasonalize(values)
    return [value - _local_median(adjusted, i, window) for i, value in enumerate(adjusted)]


def robust_zscores(values: list[float], window: int = WINDOW) -> list[float]:
    """Robust z-score (0.6745 * (r - median) / MAD) of the residuals."""
    res = residuals(values, window)
    centre = statistics.median(res)
    mad = statistics.median([abs(r - centre) for r in res])
    if mad == 0:
        # Degenerate scale (e.g. an otherwise constant series): fall back
        # to the mean absolute deviation so a lone spike still scores.
        mad = sum(abs(r - centre) for r in res) / len(res)
    if mad == 0:
        return [0.0 for _ in res]
    return [0.6745 * (r - centre) / mad for r in res]


def _severity(abs_z: float) -> str:
    if abs_z >= 6.0:
        return "high"
    if abs_z >= 4.5:
        return "medium"
    return "low"


def detect(
    values: list[float],
    threshold: float = Z_THRESHOLD,
    window: int = WINDOW,
) -> list[Detection]:
    """Return detections whose |robust z| reaches ``threshold``."""
    scores = robust_zscores(values, window)
    return [
        Detection(index=i, z=round(z, 3), severity=_severity(abs(z)))
        for i, z in enumerate(scores)
        if abs(z) >= threshold
    ]


def evaluate(detected_indices: set[int], planted_indices: set[int]) -> Metrics:
    """Precision/recall/F1 of detections against planted labels."""
    tp = len(detected_indices & planted_indices)
    fp = len(detected_indices - planted_indices)
    fn = len(planted_indices - detected_indices)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return Metrics(
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
    )
