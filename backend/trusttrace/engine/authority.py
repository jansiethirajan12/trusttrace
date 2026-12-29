"""INVESTIGATE: Authority DNA. Who can do what, and exactly how did they get that power?"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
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

    Each round looks only at what everybody held when the round began. So a permission always gets its shortest route,
    whatever order the records are in. Loops cannot run forever: each identity can gain each permission only once.
    """
    at = at or world.now
    held: Authority = defaultdict(dict)

    def allowed(who: str, perm: Perm) -> bool:
        return who not in world.disabled and (who, perm) not in world.denied

    for g in sorted(world.grants, key=lambda g: (g.granted_at, g.id)):
        if g.active(at) and allowed(g.principal, g.perm):
            held[g.principal].setdefault(g.perm, Held(g.perm, (g.principal,), g.id, basis=g.basis))

    live = sorted((d for d in world.delegations if d.active(at) and d.parent not in world.disabled
                   and d.parent != d.child), key=lambda d: d.id)  # nobody gains anything by delegating to themselves
    gained = [(None, None)]
    while gained:
        gained = []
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
                gained.append((d.child, item))
        for child, item in gained:
            held[child].setdefault(item.perm, item)
    return held


def with_unbacked_scope(world: World, only: frozenset[str] | None = None) -> World:
    """Marks what each delegation hands out although its parent had it neither at that moment nor today.

    The oldest ones are settled first, because what they hand out is something their children then really can pass on.
    Among delegations that began at the same moment, only the source is marked, not whoever passed its gift on.
    With `only`, the marks of all other delegations stay as they are.
    """
    if only is None:
        only = frozenset(d.id for d in world.delegations)

    def mark(world: World, id: str, perms: frozenset[Perm]) -> World:
        return replace(world, delegations=tuple(
            replace(d, beyond_parent=perms) if d.id == id else d for d in world.delegations))

    def unbacked(world: World, moment: datetime) -> dict[str, frozenset[Perm]]:
        """What delegations from that moment hand out, although their parent has it neither today nor had it then."""
        today, then = effective_authority(world), effective_authority(world, moment)
        return {d.id: missing for d in world.delegations if d.created_at == moment and d.id in only
                and d.active(world.now) and d.parent != d.child
                and (missing := d.scope - d.beyond_parent - today[d.parent].keys() - then[d.parent].keys())}

    world = replace(world, delegations=tuple(
        replace(d, beyond_parent=frozenset()) if d.id in only else d for d in world.delegations))
    for moment in sorted({d.created_at for d in world.delegations if d.id in only}):
        while suspects := unbacked(world, moment):
            before = {d.id: d.beyond_parent for d in world.delegations}
            for id, missing in suspects.items():
                world = mark(world, id, before[id] | missing)
            if len(suspects) == 1:
                continue
            for id in sorted(suspects, reverse=True):  # take each mark away again unless it is needed
                without = mark(world, id, before[id])
                world = mark(world, id, before[id] | unbacked(without, moment).get(id, frozenset()))
    return world


def approvals_for(world: World, identity: str, perm: Perm, at: datetime | None = None) -> str | None:
    at = at or world.now
    for a in world.approvals:
        if (a.subject == identity and perm in a.scope and a.counts and a.granted_at <= at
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
    credentials: tuple[str, ...]  # those really used for it, or else those on record for the identity
    times_used: int
    evidence: tuple[str, ...]
    instances: tuple[str, ...] = ()  # running copies of the agent that used it
    other_sources: tuple[str, ...] = ()  # further grants or delegations that give the same permission

    @property
    def chain(self) -> tuple[str, ...]:
        return ((self.origin,) if self.origin and self.origin != self.held.chain[0] else ()) + self.held.chain

    @property
    def delegated_by(self) -> str | None:
        return self.held.chain[-2] if self.held.inherited else None


def trace_lineage(world: World, identity: str, perm: Perm, authority: Authority | None = None) -> Lineage | None:
    authority = authority or effective_authority(world)
    held = authority[identity].get(perm)
    if held is None:
        return None
    steps = tuple((who, approvals_for(world, who, perm)) for who in held.chain)
    uses = [e for e in world.events if e.type == "access" and e.success
            and (e.actor, e.target, e.action) == (identity, *perm)]
    proof = [x for d in world.delegations if d.id in held.delegations for x in d.evidence]
    creds = {e.credential for e in uses if e.credential} or {c.id for c in world.credentials if c.subject == identity}
    first = world.nodes[held.chain[0]]
    # A delegation that was marked "beyond-parent" is its own origin, so it would be listed twice
    evidence = dict.fromkeys((held.grant, *held.delegations, *proof, *(e.id for e in uses[-5:])))
    return Lineage(
        identity, perm, first.id if first.type == "human" else first.owner, held, steps,
        next((who for who, approval in steps if approval is None), None),
        tuple(sorted(creds)), len(uses), tuple(evidence),
        tuple(sorted({e.instance for e in uses if e.instance})), _other_sources(world, identity, held))


def _other_sources(world: World, identity: str, held: Held) -> tuple[str, ...]:
    """Ending one route changes nothing while another one gives the same permission, so the others must be named."""
    shown, perm = held.delegations[-1] if held.delegations else held.grant, held.perm
    out = [g.id for g in world.grants if (g.principal, g.perm) == (identity, perm) and g.active(world.now)]
    routes = [d for d in world.delegations if d.child == identity != d.parent and d.active(world.now)
              and d.parent not in world.disabled
              and (d.mode == "passthrough" or perm in d.scope or perm in d.beyond_parent)]
    if any(d.id != shown for d in routes):
        # A parent that has it only thanks to this very identity adds nothing. So: who has it if this identity does not?
        others = effective_authority(replace(world, denied=world.denied | {(identity, perm)}))
        out += [d.id for d in routes if perm in d.beyond_parent or perm in others[d.parent]]
    return tuple(i for i in out if i != shown)


def perm_weight(world: World, perm: Perm, cfg: Config) -> float:
    """How powerful one permission is: strength of the action x sensitivity of the resource.

    An action or class of data that nobody has rated yet counts as the strongest one, so it cannot hide."""
    node = world.nodes[perm.resource]
    sensitivity = cfg.data_weight.get(node.data_class, max(cfg.data_weight.values())) if node.data_class else node.criticality
    return cfg.action_weight.get(perm.action, max(cfg.action_weight.values())) * sensitivity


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
    """One loop per group of identities that delegate to each other. Listing every possible loop could take forever:
    16 identities that all delegate to each other already form more loops than anyone could read."""
    g = nx.DiGraph((d.parent, d.child) for d in sorted(world.delegations, key=lambda d: d.id) if d.active(world.now))
    loops = []
    for group in nx.strongly_connected_components(g):
        start = min(group)
        if len(group) > 1 or g.has_edge(start, start):
            loops.append([edge[0] for edge in nx.find_cycle(g.subgraph(group), start)])
    return sorted(loops)
