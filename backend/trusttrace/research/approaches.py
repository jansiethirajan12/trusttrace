"""The three approaches under comparison. All of them see exactly the same records.

`static` is written independently of the engines and is meant to be a serious rival: it also knows the usual rules for
unknown accounts, missing owners, retired applications, expired credentials and unapproved use.
"""

from __future__ import annotations

from collections import defaultdict
from functools import cached_property

from ..config import Config
from ..domain import Perm, World
from ..engine.attack import IMPLIED, attack_graph, rehearse, target_value
from ..engine.authority import authority_inflation, effective_authority, perm_weight, trace_lineage
from ..engine.discovery import discover
from ..engine.drift import collect_signals, score_at

ALWAYS = 1000.0  # a plain rule was broken: every approach reports this, whatever its alert line


def _plain_rules(world: World) -> set[str]:
    """Rules that need neither a graph nor history. All three approaches get them, so they cannot decide the comparison."""
    active = {e.actor for e in world.events}
    out = {a for a in active if a not in world.nodes}
    out |= {n.id for n in world.nodes.values() if n.is_identity and n.type != "human" and n.owner is None}
    out |= {n.runs_as for n in world.nodes.values() if n.retired_at and any(
        e.actor == n.runs_as and e.ts > n.retired_at for e in world.events)}
    expiry = {c.id: c for c in world.credentials if c.expires_at}
    return out | {expiry[e.credential].subject for e in world.events
                  if e.credential in expiry and e.ts > expiry[e.credential].expires_at}


class Static:
    name = "static"

    def __init__(self, world: World, cfg: Config):
        self.world, self.cfg = world, cfg
        self.approved = {(a.subject, p) for a in world.approvals for p in a.scope
                         if a.expires_at is None or world.now < a.expires_at}
        self.held: dict[str, set[Perm]] = defaultdict(set)
        for g in world.grants:
            self.held[g.principal].add(g.perm)
        for e in world.events:
            if e.type == "access" and e.success:
                self.held[e.actor].add(Perm(e.target, e.action))

    def links(self) -> set[tuple[str, str]]:
        declared = {(d.parent, d.child) for d in self.world.delegations}
        return {(e.actor, e.target) for e in self.world.events if e.type == "token.minted"} - declared

    def excess(self, who: str) -> set[Perm]:
        return {p for p in self.held[who] if (who, p) not in self.approved}

    def inflated(self) -> set[str]:
        return {who for who in list(self.held) if self.excess(who)}

    def lineage(self, who: str, perm: Perm) -> tuple[str, ...] | None:
        if not any(g.principal == who and g.perm == perm for g in self.world.grants):
            return None
        owner = self.world.nodes[who].owner
        return (owner, who) if owner else (who,)

    def scores(self) -> dict[str, float]:
        """The per-change rule: how serious is the worst single unapproved permission?"""
        out = {who: max(perm_weight(self.world, p, self.cfg) for p in self.excess(who)) for who in self.inflated()}
        return out | dict.fromkeys(_plain_rules(self.world), ALWAYS)

    def reach(self, who: str) -> set[str]:
        """Sensitive targets that the identity's own permissions touch directly."""
        states = set()
        for resource, action in self.held[who]:
            while action:
                states.add((resource, action))
                action = IMPLIED.get(action)
        out = {r for r, a in states if target_value(self.world, f"{r}|{a}", self.cfg)}
        return out | {d.source for d in self.world.dependencies
                      if (d.target, "write") in states and target_value(self.world, f"{d.source}|disrupted", self.cfg)}


class Graph:
    name, timing = "graph", False

    def __init__(self, world: World, cfg: Config):
        self.world, self.cfg = world, cfg
        self.found = discover(world, cfg, use_timing=self.timing)
        self.authority = effective_authority(self.found.world)

    @cached_property
    def _attack(self):
        return attack_graph(self.found.world, self.authority)

    def links(self) -> set[tuple[str, str]]:
        return {(r.source, r.target) for r in self.found.hidden}

    def _inflation(self) -> dict[str, float]:
        shares = {who: authority_inflation(self.found.world, who, self.authority, self.cfg) for who in list(self.authority)}
        return {who: i.unapproved for who, i in shares.items() if i.unapproved}

    def inflated(self) -> set[str]:
        return set(self._inflation())

    def lineage(self, who: str, perm: Perm) -> tuple[str, ...] | None:
        x = trace_lineage(self.found.world, who, perm, self.authority)
        return x.chain if x else None

    def scores(self) -> dict[str, float]:
        """All unapproved authority held today, added up. It has no memory of how that came about."""
        return self._inflation() | dict.fromkeys(_plain_rules(self.world), ALWAYS)

    def reach(self, who: str) -> set[str]:
        return set(rehearse(self.found.world, who, self.cfg, with_paths=False, graph=self._attack).targets)


class Temporal(Graph):
    name, timing = "temporal", True

    def scores(self) -> dict[str, float]:
        """Trust drift: six kinds of change, unapproved use that fades, and timing links weighted by confidence."""
        drift = {who: score_at(s, self.world.now, self.cfg).score for who, s in collect_signals(self.found, self.cfg).items()}
        return drift | dict.fromkeys(_plain_rules(self.world), ALWAYS)


ALL = (Static, Graph, Temporal)
