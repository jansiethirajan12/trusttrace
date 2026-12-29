"""TRUST DRIFT: how far has each identity moved from what was approved, and when?

Step 1 turns every deviation into a dated Signal with evidence.
Step 2 scores any date by looking only at the signals active on that date.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from ..config import Config
from ..domain import Approval, Perm, World
from .authority import Held, effective_authority, perm_weight
from .discovery import Discovery

DIMENSIONS = ("permission", "delegation", "behaviour", "ownership", "lifecycle", "dependency")


@dataclass(frozen=True)
class Signal:
    identity: str
    dimension: str
    kind: str  # the detection rule
    key: str  # what it is about; repeated signals about one thing count once
    amount: float
    start: datetime
    end: datetime | None  # None means still open
    detail: str
    evidence: tuple[str, ...]
    confidence: float = 1.0

    @property
    def solved(self) -> datetime | None:
        """An unapproved action fades from the score after a while, but that does not solve anything."""
        return None if self.dimension == "behaviour" else self.end

    def active(self, at: datetime) -> bool:
        return self.start <= at and (self.end is None or at < self.end)


@dataclass(frozen=True)
class DriftScore:
    score: float  # 0 to 100
    parts: dict[str, float]  # what each dimension would score on its own
    signals: tuple[Signal, ...]


class _Approvals:
    """Answers one question quickly: from when, if ever, was this permission not approved?"""

    def __init__(self, world: World):
        self.by_need: dict[tuple[str, Perm], list[Approval]] = defaultdict(list)
        for a in world.approvals:
            for perm in a.scope if a.counts else ():
                self.by_need[(a.subject, perm)].append(a)

    def covered(self, who: str, perm: Perm, at: datetime) -> bool:
        return any(a.granted_at <= at and (a.expires_at is None or at < a.expires_at)
                   for a in self.by_need[(who, perm)])

    def ran_out(self, who: str, perm: Perm, at: datetime) -> bool:
        return any(a.expires_at and a.expires_at <= at for a in self.by_need[(who, perm)])


def collect_signals(found: Discovery, cfg: Config | None = None) -> dict[str, list[Signal]]:
    cfg = cfg or Config()
    world = found.world
    signals = (_authority(world, cfg) + _behaviour(world, cfg) + ownership_signals(world, cfg)
               + lifecycle_signals(world) + _dependencies(found))
    out: dict[str, list[Signal]] = defaultdict(list)
    for s in sorted(signals, key=lambda s: (s.start, s.identity, s.kind, s.key)):
        out[s.identity].append(s)
    return dict(out)


def _authority(world: World, cfg: Config) -> list[Signal]:
    """Unapproved authority. Given directly it is permission drift; inherited, it is delegation drift.

    Power can only change on days when a grant, delegation or approval begins or ends. So we look at each of those days,
    and note when unapproved power appeared and when it was taken away or approved. A solved problem stays in the history.
    """
    approvals, out = _Approvals(world), []
    grants = {g.id for g in world.grants}
    delegations = {d.id: d for d in world.delegations}
    days = {world.now}
    for g in world.grants:
        days |= {g.granted_at, g.ended_at}
    for d in world.delegations:
        days |= {d.created_at, d.ended_at}
    for a in world.approvals:
        days |= {a.granted_at, a.expires_at} if a.counts else set()

    def signal(who: str, perm: Perm, since: datetime, end: datetime | None, held: Held) -> Signal:
        links = [delegations[d] for d in held.delegations]
        kind = ("expired-approval" if approvals.ran_out(who, perm, since)
                else "inherited-excess" if held.inherited else "excess-permission")
        source = f"inherited from {held.chain[-2]}" if held.inherited else "held directly"
        proof = ((held.grant,) if held.grant in grants else ()) + held.delegations + tuple(x for d in links for x in d.evidence)
        return Signal(who, "delegation" if held.inherited else "permission", kind, str(perm), perm_weight(world, perm, cfg),
                      since, end, f"{perm} {source}, without approval", proof)

    still_open: dict[tuple[str, Perm], tuple[datetime, Held]] = {}
    for day in sorted(d for d in days if d and d <= world.now):
        excess = {(who, perm): held for who, perms in effective_authority(world, day).items()
                  for perm, held in perms.items() if not approvals.covered(who, perm, day)}
        for need in still_open.keys() - excess.keys():
            since, held = still_open.pop(need)
            out.append(signal(*need, since, day, held))
        for need, held in excess.items():
            still_open[need] = (still_open[need][0] if need in still_open else day, held)
    return out + [signal(*need, since, None, held) for need, (since, held) in still_open.items()]


def _behaviour(world: World, cfg: Config) -> list[Signal]:
    """Unapproved actions really carried out. Each one counts for a limited time, then fades."""
    approvals, window = _Approvals(world), timedelta(days=cfg.behaviour_window_days)
    return [Signal(e.actor, "behaviour", "unapproved-use", str(perm), perm_weight(world, perm, cfg),
                   e.ts, e.ts + window, f"used {perm} without approval", (e.id,))
            for e in world.events if e.type == "access" and e.success
            and not approvals.covered(e.actor, perm := Perm(e.target, e.action), e.ts)]


def ownership_signals(world: World, cfg: Config) -> list[Signal]:
    out = []
    for n in world.nodes.values():
        if not n.is_identity or n.type == "human":
            continue
        if not n.registered:
            out.append(Signal(n.id, "ownership", "unregistered", n.id, 1, n.created_at, None,
                              "active but not in the registry", _first_event(world, n.id)))
        elif n.owner is None:
            # The registry does not say when the owner disappeared, so this counts from creation
            out.append(Signal(n.id, "ownership", "no-owner", n.id, 1, n.created_at, None, "has no owner",
                              _first_event(world, n.id)))
    grace = timedelta(days=cfg.owner_change_grace_days)
    for e in world.events:
        if e.type != "owner.changed":
            continue
        approved = min((a.granted_at for a in world.approvals if a.subject == e.target and a.granted_at >= e.ts), default=None)
        if approved is None or approved > e.ts + grace:  # a late approval ends the problem, but it did exist
            out.append(Signal(e.target, "ownership", "ungoverned-owner-change", e.id, 1, e.ts, approved,
                              f"ownership moved to {e.actor} and nobody approved it{' in time' if approved else ''}", (e.id,)))
    return out


def _first_event(world: World, who: str) -> tuple[str, ...]:
    return next(((e.id,) for e in world.events if e.actor == who), ())


def lifecycle_signals(world: World) -> list[Signal]:
    out = []
    for n in world.nodes.values():
        if n.retired_at and n.runs_as:
            late = [e.id for e in world.events if e.actor == n.runs_as and e.success and e.ts > n.retired_at]
            if late:
                out.append(Signal(n.runs_as, "lifecycle", "orphaned-account", n.id, 1, n.retired_at, None,
                                  f"still active although {n.id} was retired", tuple(late[:5])))
    for c in world.credentials:
        if c.expires_at and c.expires_at <= world.now:
            late = [e.id for e in world.events if e.credential == c.id and e.success and e.ts >= c.expires_at]
            if late:
                out.append(Signal(c.subject, "lifecycle", "expired-credential", c.id, 1, c.expires_at, None,
                                  f"{c.id} is still used after it expired", tuple(late[:5])))
    return out


def _dependencies(found: Discovery) -> list[Signal]:
    """Undeclared links to other identities, scaled by how sure we are that the link is real."""
    return [Signal(who, "dependency", "undeclared-link", f"{r.source}>{r.target}", r.confidence, r.first_seen, None,
                   f"undeclared link {r.source} -> {r.target}", r.evidence[:5], r.confidence)
            for r in found.hidden for who in (r.source, r.target)]


def score_at(signals: list[Signal], at: datetime, cfg: Config | None = None) -> DriftScore:
    """Each dimension: weight x amount / (amount + half), so early changes matter most and it levels off.
    Combined: 1 - (1-a)(1-b)..., so several modest parts add up but never pass 100."""
    cfg = cfg or Config()
    active = tuple(s for s in signals if s.active(at))
    amounts: dict[str, dict[str, float]] = defaultdict(dict)
    for s in active:
        amounts[s.dimension][s.key] = max(s.amount, amounts[s.dimension].get(s.key, 0))
    parts, untouched = {}, 1.0
    for dim in DIMENSIONS:
        if total := sum(amounts[dim].values()):
            part = cfg.drift_weight[dim] * total / (total + cfg.drift_half[dim])
            parts[dim] = round(100 * part, 1)
            untouched *= 1 - part
    return DriftScore(round(100 * (1 - untouched), 1), parts, active)
