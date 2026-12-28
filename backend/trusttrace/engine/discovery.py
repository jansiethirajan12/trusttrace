"""DISCOVER: compare what the logs show with what the registry says.

Relationships come out in two strengths, and they are never mixed:
  observed  a log line states it directly
  inferred  we deduced it; confidence and reasoning are attached
"""

from __future__ import annotations

import math
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from ..config import Config
from ..domain import Delegation, Event, Grant, Node, Perm, World
from .authority import effective_authority


@dataclass(frozen=True)
class Relationship:
    source: str
    target: str
    kind: str
    status: str  # observed or inferred
    confidence: float
    evidence: tuple[str, ...]
    first_seen: datetime
    last_seen: datetime
    method: str
    explanation: str


@dataclass(frozen=True)
class Issue:
    rule: str
    subject: str
    detail: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class Discovery:
    world: World  # the registry plus everything the logs revealed
    relationships: tuple[Relationship, ...]
    issues: tuple[Issue, ...]

    @property
    def hidden(self) -> list[Relationship]:
        """Identity-to-identity links that the registry does not mention."""
        return [r for r in self.relationships if r.kind != "accesses"]


def discover(world: World, cfg: Config | None = None, use_timing: bool = True) -> Discovery:
    cfg = cfg or Config()
    links = _minted_tokens(world)
    known = {(d.parent, d.child) for d in world.delegations} | {(r.source, r.target) for r in links}
    by_trace = _shared_traces(world, cfg, known)
    links += by_trace
    if use_timing:
        known |= {(r.source, r.target) for r in by_trace}
        links += _suspicious_timing(world, cfg, known)
    full = _reconstruct(world)
    return Discovery(full, tuple(links + _accesses(world)), tuple(_issues(world, full)))


def _relationship(src: str, dst: str, kind: str, status: str, conf: float, events: list[Event],
                  method: str, why: str) -> Relationship:
    return Relationship(src, dst, kind, status, round(conf, 2), tuple(e.id for e in events),
                        min(e.ts for e in events), max(e.ts for e in events), method, why)


def _accesses(world: World) -> list[Relationship]:
    seen: dict[tuple[str, str], list[Event]] = defaultdict(list)
    for e in world.events:
        if e.type == "access" and e.success:
            seen[(e.actor, e.target)].append(e)
    return [_relationship(a, t, "accesses", "observed", 1.0, ev, "direct log", f"{len(ev)} successful calls logged")
            for (a, t), ev in seen.items()]


def _minted_tokens(world: World) -> list[Relationship]:
    """The token service logged one identity issuing a token to another: direct proof of delegation."""
    declared = {(d.parent, d.child) for d in world.delegations}
    return [_relationship(e.actor, e.target, "delegates_to", "observed", 1.0, [e], "token log",
                          f"{e.actor} issued {e.target} a token covering {', '.join(sorted(map(str, e.scope)))}")
            for e in world.events if e.type == "token.minted" and (e.actor, e.target) not in declared]


def _shared_traces(world: World, cfg: Config, known: set[tuple[str, str]]) -> list[Relationship]:
    """A trace id follows one request through many systems. If X's action and then Y's action
    repeatedly carry the same trace id, Y was probably working for X."""
    traces: dict[str, list[Event]] = defaultdict(list)
    for e in world.events:
        if e.trace:
            traces[e.trace].append(e)
    pairs: dict[tuple[str, str], list[Event]] = defaultdict(list)
    for events in traces.values():
        for before, after in zip(events, events[1:], strict=False):
            if before.actor != after.actor:
                pairs[(before.actor, after.actor)] += [before, after]
    found = []
    for (x, y), events in pairs.items():
        n = len(events) // 2
        if (x, y) in known or n < cfg.trace_min_count:
            continue
        found.append(_relationship(y, x, "executes_on_behalf_of", "inferred", min(0.95, n / (n + 1)), events,
                                   "shared trace", f"{y} acted after {x} within the same trace {n} times"))
    # Stored as source = caller, target = callee, like every other link
    return [replace(r, source=r.target, target=r.source, kind="communicates_with") for r in found]


def _suspicious_timing(world: World, cfg: Config, known: set[tuple[str, str]]) -> list[Relationship]:
    """Does Y nearly always act seconds after X? We calculate how likely that would be by pure chance
    and only report a link when chance is a very poor explanation."""
    machines = defaultdict(list)
    for e in world.events:
        if not e.actor.startswith("human:"):
            machines[e.actor].append(e)
    stamps = {a: [e.ts for e in ev] for a, ev in machines.items()}
    span = (world.events[-1].ts - world.events[0].ts).total_seconds()
    window = timedelta(seconds=cfg.timing_window_seconds)
    found = []
    for y, y_events in machines.items():
        for x, x_times in stamps.items():
            if x == y or (x, y) in known or (y, x) in known:
                continue
            hits: list[Event] = []
            for e in y_events:
                i = bisect_left(x_times, e.ts) - 1
                if i >= 0 and e.ts - x_times[i] <= window:
                    hits += [machines[x][i], e]
            k, n = len(hits) // 2, len(y_events)
            if k < cfg.timing_min_count:
                continue
            by_chance = min(1.0, len(x_times) * cfg.timing_window_seconds / span)
            p = _chance_of_at_least(k, n, by_chance)
            if p <= cfg.timing_max_chance:
                found.append(_relationship(
                    x, y, "communicates_with", "inferred", min(0.75, 0.3 + 0.5 * k / n), hits, "timing",
                    f"{k} of {n} actions by {y} came within {cfg.timing_window_seconds:g}s of {x}; "
                    f"probability by coincidence {p:.0e}. A shared schedule could also explain this"))
    return found


def _chance_of_at_least(k: int, n: int, p: float) -> float:
    """Binomial tail: probability of k or more hits in n tries."""
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def _reconstruct(world: World) -> World:
    """Add what the logs proved. Inferred links are NOT turned into permissions: a guess grants nothing."""
    nodes = dict(world.nodes)
    first: dict[str, Event] = {}
    for e in world.events:
        first.setdefault(e.actor, e)
    for actor, e in first.items():
        if actor not in nodes:
            kind = "ai_agent" if e.source == "agent-tool-log" else "unknown"
            nodes[actor] = Node(actor, kind, actor.split(":", 1)[1], e.ts, registered=False, monitored=0.0)

    minted = [e for e in world.events if e.type == "token.minted"]
    delegations = list(world.delegations) + [
        Delegation(f"dlg-{e.id}", e.actor, e.target, "scoped", e.ts, e.scope, status="observed", evidence=(e.id,))
        for e in minted]
    base = replace(world, nodes=nodes, delegations=tuple(delegations))

    authority = effective_authority(base)
    base = replace(base, delegations=tuple(
        replace(d, beyond_parent=frozenset(d.scope - authority[d.parent].keys())) for d in base.delegations))

    # Successful use without any recorded permission: record the permission as observed
    seen: dict[tuple[str, Perm], datetime] = {}
    for e in world.events:
        perm = Perm(e.target, e.action)
        if e.type == "access" and e.success and perm not in authority[e.actor]:
            seen.setdefault((e.actor, perm), e.ts)
    extra = tuple(Grant(f"observed-{i:03}", who, perm, ts, basis="observed")
                  for i, ((who, perm), ts) in enumerate(seen.items(), 1))
    return replace(base, grants=base.grants + extra)


def _issues(world: World, full: World) -> list[Issue]:
    by_actor: dict[str, list[Event]] = defaultdict(list)
    for e in world.events:
        by_actor[e.actor].append(e)
    issues = []
    retired = {n.runs_as: n.id for n in full.nodes.values() if n.status == "decommissioned"}
    for n in full.nodes.values():
        if not n.is_identity:
            continue
        ev = tuple(e.id for e in by_actor[n.id])
        if not n.registered:
            issues.append(Issue("unregistered-identity", n.id, f"active in {len(ev)} log events, not in registry", ev))
        elif n.owner is None and n.type != "human":
            issues.append(Issue("no-owner", n.id, "nobody is accountable for this identity", ev[-5:]))
        if n.id in retired and ev:
            issues.append(Issue("orphaned-account", n.id, f"still active although {retired[n.id]} was retired", ev[-5:]))
    return issues
