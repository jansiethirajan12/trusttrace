"""TRUST DEBT: what unresolved identity problems cost, how that grows, and what to fix first.

Debt reuses the drift signals, so both features always agree about the facts.

    one item  = points x (1 + interest) ^ months open
    identity  = sum of its items x (1 + 0.25 for each extra KIND of problem)

This is a prioritisation model invented for this project. The points are not money or probability.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from ..config import Config
from ..domain import Perm, World
from .attack import rehearse
from .authority import effective_authority
from .discovery import Discovery
from .drift import Signal

MONTH = timedelta(days=30)


@dataclass(frozen=True)
class DebtItem:
    identity: str
    kind: str
    key: str
    points: float
    opened: datetime
    detail: str
    evidence: tuple[str, ...]
    closed: datetime | None = None  # when it was solved; from then on it costs nothing

    def open(self, at: datetime) -> bool:
        return self.opened <= at and (self.closed is None or at < self.closed)

    def value(self, at: datetime, cfg: Config) -> float:
        if not self.open(at):
            return 0.0
        months = min((at - self.opened) / MONTH, cfg.debt_max_months)
        return self.points * (1 + cfg.debt_monthly_interest) ** months


@dataclass(frozen=True)
class Payoff:
    item: DebtItem
    saves: float


class TrustDebt:
    def __init__(self, items: list[DebtItem], cfg: Config | None = None):
        self.items, self.cfg = items, cfg or Config()
        self.by_identity: dict[str, list[DebtItem]] = defaultdict(list)
        for i in items:
            self.by_identity[i.identity].append(i)

    def _cost(self, items: list[DebtItem], at: datetime) -> float:
        still_open = [i for i in items if i.open(at)]
        kinds = len({i.kind for i in still_open})
        return sum(i.value(at, self.cfg) for i in still_open) * (1 + self.cfg.debt_combination * max(0, kinds - 1))

    def of(self, identity: str, at: datetime) -> float:
        return round(self._cost(self.by_identity.get(identity, []), at), 1)

    def total(self, at: datetime) -> float:
        return round(sum(self._cost(items, at) for items in self.by_identity.values()), 1)

    def by_kind(self, at: datetime) -> dict[str, float]:
        """The open items by kind of problem, without the extra for combinations. Largest first."""
        sums: dict[str, float] = defaultdict(float)
        for i in self.items:
            if i.open(at):
                sums[i.kind] += i.value(at, self.cfg)
        return dict(sorted(((k, round(v, 1)) for k, v in sums.items()), key=lambda x: (-x[1], x[0])))

    def payoffs(self, at: datetime) -> list[Payoff]:
        """What resolving each single item would save today, best first.
        This includes the combination cost that disappears along with it."""
        out = []
        for items in self.by_identity.values():
            before = self._cost(items, at)
            out += [Payoff(i, round(before - self._cost([x for x in items if x is not i], at), 1))
                    for i in items if i.open(at)]
        return sorted(out, key=lambda p: (-p.saves, p.item.identity, p.item.key))


def build_debt(found: Discovery, signals: dict[str, list[Signal]], cfg: Config | None = None) -> TrustDebt:
    cfg = cfg or Config()
    items = []
    for identity, ss in signals.items():
        for s in ss:
            if s.dimension == "behaviour":
                continue  # the unapproved permission behind it is already counted
            points = cfg.debt_points[s.kind] * s.confidence if s.kind in cfg.debt_points else s.amount
            items.append(DebtItem(identity, s.kind, s.key, points, s.start, s.detail, s.evidence, s.end))
    return TrustDebt(items + dormant_credentials(found.world, cfg), cfg)


def dormant_credentials(world: World, cfg: Config) -> list[DebtItem]:
    last = {e.credential: e for e in world.events if e.credential}
    limit, out = timedelta(days=cfg.dormant_days), []
    for c in world.credentials:
        e = last.get(c.id)
        # Without any use on record, the most we can say is "unused since our logs begin"
        since = e.ts if e else max(c.created_at, world.events[0].ts if world.events else world.now)
        if world.now - since > limit:
            detail = f"{c.id} last used {since:%d %b %Y}" if e else f"{c.id} never used in the available logs"
            out.append(DebtItem(c.subject, "dormant-credential", c.id, cfg.debt_points["dormant-credential"],
                                since + limit, detail, (c.id, *((e.id,) if e else ()))))
    return out


@dataclass(frozen=True)
class Combination:
    """Several minor-looking permissions that together reach more than any one of them does."""

    identity: str
    items: tuple[DebtItem, ...]
    worst_alone: float
    together: float


def risky_combinations(world: World, debt: TrustDebt, cfg: Config | None = None) -> list[Combination]:
    """RESEARCH QUESTION: do individually low-severity problems combine into high exposure?

    For each identity we rehearse a breach with each minor unapproved permission alone, then with
    all of them. Only identities where the whole is worse than its worst part are returned.
    """
    cfg = cfg or Config()
    authority = effective_authority(world)
    out = []
    for identity, items in debt.by_identity.items():
        extra = {str(p): p for p in authority.get(identity, {})}
        items = [i for i in items if i.open(world.now)]
        minor = [i for i in items if i.key in extra and i.points <= cfg.low_severity]
        if len(minor) < 2:
            continue
        unapproved = {extra[i.key] for i in items if i.key in extra}

        def exposure(keep: set[Perm], who: str = identity, all_extra: set[Perm] = unapproved) -> float:
            trial = replace(world, denied=world.denied | {(who, p) for p in all_extra - keep})
            return rehearse(trial, who, cfg, with_paths=False).exposure

        base = exposure(set())
        alone = max(exposure({extra[i.key]}) for i in minor) - base
        together = exposure({extra[i.key] for i in minor}) - base
        if together > alone:
            out.append(Combination(identity, tuple(minor), alone, together))
    return sorted(out, key=lambda c: -c.together)
