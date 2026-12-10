"""Deterministic synthetic dataset: 365 days of daily sales.

The series combines a linear trend, weekly seasonality and Gaussian noise.
Twelve anomalies (spikes and drops) are planted at fixed, well-spread
positions and labelled, so detection quality can be measured against
ground truth.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

DEFAULT_SEED = 42
DAYS = 365
PLANTED_ANOMALIES = 12


@dataclass(frozen=True)
class DataPoint:
    day: int  # 1-based day index
    value: float
    planted_anomaly: bool = False


def _anomaly_positions(rng: random.Random, days: int, count: int) -> list[int]:
    """Pick ``count`` 0-based positions, at least 14 days apart and away
    from the series edges, deterministically for a given RNG state."""
    positions: list[int] = []
    attempts = 0
    while len(positions) < count and attempts < 10000:
        attempts += 1
        candidate = rng.randrange(10, days - 10)
        if all(abs(candidate - p) >= 14 for p in positions):
            positions.append(candidate)
    if len(positions) < count:  # pragma: no cover - defensive
        raise RuntimeError("could not place anomalies with required spacing")
    return sorted(positions)


def generate_series(
    seed: int = DEFAULT_SEED,
    days: int = DAYS,
    planted: int = PLANTED_ANOMALIES,
) -> list[DataPoint]:
    """Generate the labelled synthetic series.

    The same seed always yields the same series, including the same
    anomaly positions and magnitudes.
    """
    rng = random.Random(seed)

    base_level = 220.0
    trend_per_day = 0.18
    weekly_amplitude = 28.0
    noise_sigma = 8.0

    values: list[float] = []
    for index in range(days):
        trend = base_level + trend_per_day * index
        weekly = weekly_amplitude * math.sin(2 * math.pi * (index % 7) / 7.0)
        # A gentle monthly wave keeps the series from looking purely weekly.
        monthly = 10.0 * math.sin(2 * math.pi * index / 30.0)
        noise = rng.gauss(0.0, noise_sigma)
        values.append(trend + weekly + monthly + noise)

    positions = _anomaly_positions(rng, days, planted)
    for order, position in enumerate(positions):
        magnitude = rng.uniform(75.0, 140.0)
        if order % 2 == 0:
            values[position] += magnitude  # spike
        else:
            values[position] -= magnitude  # drop

    planted_set = set(positions)
    return [
        DataPoint(day=index + 1, value=round(value, 2), planted_anomaly=index in planted_set)
        for index, value in enumerate(values)
    ]
