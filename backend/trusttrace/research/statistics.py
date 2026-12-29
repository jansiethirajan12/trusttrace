"""Averages over companies, with 95% intervals.

A percentile bootstrap: draw as many companies as we have, with replacement, take the mean, repeat, and keep the middle 95%.
The company is the unit. Identities inside one company are not independent, so counting them
one by one would overstate certainty.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from statistics import fmean

from .protocol import RESAMPLES


def summary(values: Sequence[float | None]) -> dict:
    """Companies where there was nothing to measure are left out, and `n` says how many remain."""
    known = [v for v in values if v is not None]
    if not known:
        return {"mean": None, "low": None, "high": None, "n": 0}
    rng = random.Random(0)
    means = sorted(fmean(rng.choices(known, k=len(known))) for _ in range(RESAMPLES))
    edge = round(0.025 * RESAMPLES)
    return {"mean": round(fmean(known), 4), "low": round(means[edge], 4), "high": round(means[-edge - 1], 4), "n": len(known)}


def difference(a: Sequence[float | None], b: Sequence[float | None]) -> dict:
    """a minus b, company by company. Pairing removes the part of the variation that both share."""
    return summary([None if x is None or y is None else x - y for x, y in zip(a, b, strict=True)])


def lowest_line(rates_at: dict[float, float], limit: float) -> float:
    """The lowest alert line that keeps false alarms within the limit there and at every higher line."""
    chosen = None
    for line in sorted(rates_at, reverse=True):
        if rates_at[line] > limit:
            break
        chosen = line
    if chosen is None:
        raise ValueError("no alert line keeps false alarms within the limit")
    return chosen
