"""Drift over time: a weekly score, the shape of the change, and a readable timeline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise

from ..config import Config
from .drift import DriftScore, Signal, score_at


@dataclass(frozen=True)
class DriftHistory:
    identity: str
    points: tuple[tuple[datetime, float], ...]
    now: DriftScore
    pattern: str
    first_alert: datetime | None
    combined_only: bool  # over the alert line, although no single dimension is

    @property
    def largest_step(self) -> float:
        return round(max((b - a for (_, a), (_, b) in pairwise(self.points)), default=0.0), 1)


def drift_history(identity: str, signals: list[Signal], start: datetime, now: datetime,
                  cfg: Config | None = None, every: timedelta = timedelta(days=7)) -> DriftHistory:
    """Score the identity once per interval, always ending exactly at `now`."""
    cfg = cfg or Config()
    moments = []
    t = now
    while t >= start:
        moments.append(t)
        t -= every
    points = tuple((t, score_at(signals, t, cfg).score) for t in reversed(moments))
    current = score_at(signals, now, cfg)
    return DriftHistory(
        identity, points, current, _pattern(points, cfg),
        next((t for t, s in points if s >= cfg.drift_alert), None),
        current.score >= cfg.drift_alert and all(p < cfg.drift_alert for p in current.parts.values()))


def _pattern(points: tuple[tuple[datetime, float], ...], cfg: Config) -> str:
    """
    quiet     never crossed the alert line
    standing  was already over it when our records begin
    sudden    crossed it, helped by one large weekly jump
    gradual   crossed it although no single week looked alarming
    """
    scores = [s for _, s in points]
    if max(scores, default=0) < cfg.drift_alert:
        return "quiet"
    if scores[0] >= cfg.drift_alert:
        return "standing"
    crossed = next(i for i, s in enumerate(scores) if s >= cfg.drift_alert)
    steps = [b - a for a, b in pairwise(scores[: crossed + 1])]
    return "sudden" if max(steps) >= cfg.drift_sudden_step else "gradual"


def timeline(signals: list[Signal]) -> list[Signal]:
    """Each distinct problem once, in date order. One that was solved and came back is listed again."""
    seen, out = set(), []
    for s in sorted(signals, key=lambda s: s.start):
        again = None if s.dimension == "behaviour" else s.start  # repeating an action is not a new problem
        if (s.kind, s.key, again) not in seen:
            seen.add((s.kind, s.key, again))
            out.append(s)
    return out
