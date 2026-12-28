"""INVESTIGATE: Authority DNA. Who can do what, and exactly how did they get that power?"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

import networkx as nx

from ..config import Config
from ..domain import Perm, World


@dataclass(frozen=True)
class Held:
    """One permission an identity really has, and the route by which it arrived."""

    perm: Perm
    chain: tuple[str, ...]  # identities from the original holder down to this one
    grant: str  # the record it all started from
    delegations: tuple[str, ...] = ()
    basis: str = "declared"

    @property
    def inherited(self) -> bool:
        return len(self.chain) > 1


Authority = dict[str, dict[Perm, Held]]


def effective_authority(world: World, at: datetime | None = None) -> Authority:
    """Direct grants first, then push permissions down every delegation until nothing changes.

    Repeating until stable handles chains of any length, and loops cannot run forever
    because each identity can gain each permission only once.
    """
    at = at or world.now
    held: Authority = defaultdict(dict)

    def allowed(who: str, perm: Perm) -> bool:
        return who not in world.disabled and (who, perm) not in world.denied

    for g in world.grants:
        if g.active(at) and allowed(g.principal, g.perm):
            held[g.principal].setdefault(g.perm, Held(g.perm, (g.principal,), g.id, basis=g.basis))

    live = [d for d in world.delegations if d.active(at) and d.parent not in world.disabled]
    changed = True
    while changed:
        changed = False
        for d in live:
            parent = held[d.parent]
            offered = set(parent) if d.mode == "passthrough" else d.scope & parent.keys()
            for perm in sorted(offered | d.beyond_parent):
                if perm in held[d.child] or not allowed(d.child, perm):
                    continue
                if perm in parent:
                    p = parent[perm]
                    item = Held(perm, (*p.chain, d.child), p.grant, (*p.delegations, d.id), p.basis)
                else:  # the parent handed out something it never had
                    item = Held(perm, (d.parent, d.child), d.id, (d.id,), "beyond-parent")
                held[d.child][perm] = item
                changed = True
    return held


def approvals_for(world: World, identity: str, perm: Perm, at: datetime | None = None) -> str | None:
    at = at or world.now
    for a in world.approvals:
        if (a.subject == identity and perm in a.scope and a.granted_at <= at
                and (a.expires_at is None or at < a.expires_at)):
            return a.id
    return None


@dataclass(frozen=True)
class Lineage:
    """The full story of one permission."""

    identity: str
    perm: Perm
    origin: str | None  # accountable human; None if there is a gap
    held: Held
    approvals: tuple[tuple[str, str | None], ...]  # approval at each step of the chain
    approval_lost_at: str | None
    credential: str | None
    times_used: int
    evidence: tuple[str, ...]

    @property
    def chain(self) -> tuple[str, ...]:
        return ((self.origin,) if self.origin else ()) + self.held.chain


def trace_lineage(world: World, identity: str, perm: Perm, authority: Authority | None = None) -> Lineage | None:
    authority = authority or effective_authority(world)
    held = authority[identity].get(perm)
    if held is None:
        return None
    steps = tuple((who, approvals_for(world, who, perm)) for who in held.chain)
    used = [e.id for e in world.events if e.actor == identity and e.target == perm.resource and e.action == perm.action]
    proof = [x for d in world.delegations if d.id in held.delegations for x in d.evidence]
    cred = next((c.id for c in world.credentials if c.subject == identity), None) or next(
        (e.credential for e in world.events if e.actor == identity and e.credential), None)
    return Lineage(
        identity, perm, world.nodes[held.chain[0]].owner, held, steps,
        next((who for who, approval in steps if approval is None), None),
        cred, len(used), (held.grant, *held.delegations, *proof, *used[-5:]))


def perm_weight(world: World, perm: Perm, cfg: Config) -> float:
    """How powerful one permission is: strength of the action x sensitivity of the resource."""
    node = world.nodes[perm.resource]
    sensitivity = cfg.data_weight[node.data_class] if node.data_class else node.criticality
    return cfg.action_weight[perm.action] * sensitivity


@dataclass(frozen=True)
class Inflation:
    """Authority Inflation: the share of an identity's real power that nobody approved for it."""

    identity: str
    approved: float
    unapproved: float
    excess: tuple[tuple[Perm, float], ...]  # biggest contributors first

    @property
    def share(self) -> float:
        total = self.approved + self.unapproved
        return self.unapproved / total if total else 0.0


def authority_inflation(world: World, identity: str, authority: Authority, cfg: Config | None = None) -> Inflation:
    cfg = cfg or Config()
    good, excess = 0.0, []
    for perm in authority[identity]:
        w = perm_weight(world, perm, cfg)
        if approvals_for(world, identity, perm):
            good += w
        else:
            excess.append((perm, w))
    excess.sort(key=lambda x: (-x[1], x[0]))
    return Inflation(identity, good, sum(w for _, w in excess), tuple(excess))


def circular_trust(world: World) -> list[list[str]]:
    g = nx.DiGraph((d.parent, d.child) for d in world.delegations if d.active(world.now))
    return list(nx.simple_cycles(g))
