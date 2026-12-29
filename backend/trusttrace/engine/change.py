"""SECURITY CHANGE IMPACT: what would this planned change do to the company's trust, before anyone builds it?

Build a copy of the company in which the change is already live, then compare the two. Everything reported is a
difference between "before" and "after". The real records are never touched.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from itertools import pairwise

import networkx as nx

from ..config import Config
from ..domain import Change, Perm, World
from .attack import Path, Rehearsal, attack_graph, place, rehearse
from .authority import approvals_for, effective_authority, perm_weight, with_unbacked_scope
from .remediation import Work, legitimate_work

SYSTEMS = ("application", "data_asset")
NEW_TYPES = {"human", "ai_agent", "sub_agent", "service_account", "cloud_workload", "application", "data_asset",
             "vendor", "business_service"}
CONTROL = {"runtime-takeover": "administering or deploying {a} gives control of {b}",
           "stored-secrets": "administering {a} exposes the credentials of {b}",
           "instruct-agent": "{a} can give instructions to {b}"}


class ChangeError(ValueError):
    """The plan contradicts itself or the company, so any assessment of it would be meaningless."""


def check_change(world: World, change: Change, cfg: Config) -> None:
    """A misspelled name must stop the assessment. Otherwise the plan would look harmless simply because it matches nothing."""
    problems: list[str] = []
    nodes = {**world.nodes, **{n.id: n for n in change.nodes}}

    def expect(ok: object, problem: str) -> None:
        if not ok:
            problems.append(problem)

    def known(id: str | None, what: str, *types: str) -> None:
        if id is not None:
            expect(id in nodes and (not types or nodes[id].type in types), f"{what}: unknown or unsuitable {id}")

    def identity(id: str, what: str) -> None:
        expect(id in nodes and nodes[id].is_identity, f"{what}: {id} is not a known identity")

    def permission(p: Perm, what: str) -> None:
        known(p.resource, what, *SYSTEMS)
        expect(p.action in cfg.action_weight, f"{what}: unknown action {p.action}")

    records = {r.id for r in (*world.grants, *world.delegations, *world.credentials, *world.approvals)}
    new = [r.id for r in (*change.nodes, *change.grants, *change.delegations, *change.credentials, *change.approvals)]
    expect(len(new) == len(set(new)), "two new records share an id")
    for taken in sorted(set(new) & (records | set(world.nodes))):
        problems.append(f"{taken} already exists")
    for n in change.nodes:
        expect(":" in n.id, f"{n.id}: an id looks like app:name")
        expect(n.type in NEW_TYPES, f"{n.id}: unknown type {n.type}")
        expect(1 <= n.criticality <= 5, f"{n.id}: criticality goes from 1 to 5")
        expect(n.data_class is None or (n.type == "data_asset" and n.data_class in cfg.data_weight),
               f"{n.id}: unsuitable data class {n.data_class}")
        expect(n.type != "data_asset" or n.data_class, f"{n.id}: a data asset needs a data class")
        known(n.owner, f"owner of {n.id}", "human")
        known(n.vendor, f"vendor of {n.id}", "vendor")
        if n.runs_as is not None:
            identity(n.runs_as, f"{n.id} runs as")
    for g in change.grants:
        identity(g.principal, g.id)
        permission(g.perm, g.id)
    for d in change.delegations:
        identity(d.parent, d.id)
        identity(d.child, d.id)
        expect(d.parent != d.child, f"{d.id}: an identity cannot delegate to itself")
        expect(d.mode in ("passthrough", "scoped"), f"{d.id}: mode must be passthrough or scoped")
        for p in d.scope:
            permission(p, d.id)
    for c in change.credentials:
        identity(c.subject, c.id)
        known(c.stored_in, c.id, "application")
    for a in change.approvals:
        identity(a.subject, a.id)
        for p in a.scope:
            permission(p, a.id)
    for d in change.dependencies:
        known(d.source, "dependency", "application", "business_service")
        known(d.target, "dependency", *SYSTEMS)
    for w in change.workflows:
        known(w.service, w.id, "business_service")
        for s in w.steps:
            identity(s.principal, w.id)
            permission(s.perm, w.id)
    removable = {r.id for r in (*world.grants, *world.delegations, *world.credentials)}
    for id in sorted(change.removes - removable):
        problems.append(f"cannot remove {id}: no such permission, delegation or credential")
    if problems:
        raise ChangeError("; ".join(problems))


def apply_change(world: World, change: Change) -> World:
    """The company as if the change were live today. Planned dates are moved to now, or nothing would be active yet."""
    now = world.now

    def kept(records: Iterable) -> tuple:
        return tuple(r for r in records if r.id not in change.removes)

    after = replace(
        world, nodes={**world.nodes, **{n.id: replace(n, created_at=now) for n in change.nodes}},
        grants=kept(world.grants) + tuple(replace(g, granted_at=now) for g in change.grants),
        delegations=kept(world.delegations),
        credentials=kept(world.credentials) + tuple(replace(c, created_at=now) for c in change.credentials),
        approvals=world.approvals + tuple(replace(a, granted_at=now) for a in change.approvals),
        dependencies=world.dependencies + tuple(replace(d, since=now) for d in change.dependencies))
    if not change.delegations:
        return after
    # A plan may hand out something the parent never held itself. Discovery treats real delegations the same way
    added = tuple(replace(d, created_at=now) for d in change.delegations)
    return with_unbacked_scope(replace(after, delegations=after.delegations + added), frozenset(d.id for d in added))


@dataclass(frozen=True)
class Link:
    source: str
    target: str
    kind: str
    detail: str


@dataclass(frozen=True)
class Reach:
    """What controlling one identity would give an attacker, before and after."""

    identity: str
    is_new: bool
    before: float
    after: float
    new_targets: tuple[str, ...]
    new_paths: tuple[Path, ...]
    relies_on: tuple[str, ...]  # unapproved permissions that ALREADY exist and that the new paths make use of
    gained: float  # exposure of what became reachable, not offset by what was lost at the same time
    lost: float

    @property
    def rise(self) -> float:
        return round(self.after - self.before, 2)


@dataclass(frozen=True)
class Unapproved:
    identity: str
    perm: Perm
    weight: float
    chain: tuple[str, ...]


@dataclass(frozen=True)
class Impact:
    change: Change
    new_identities: tuple[str, ...]
    new_systems: tuple[str, ...]
    links: tuple[Link, ...]  # new trust relationships the plan states
    control: tuple[Link, ...]  # new ways in which one position gives control of an identity (calculated)
    reach: tuple[Reach, ...]  # only identities whose position changed
    touched: tuple[str, ...]  # existing items the plan names
    exposed: tuple[str, ...]  # existing systems and services somebody could newly reach
    unapproved: tuple[Unapproved, ...]  # authority the change creates without approval, inherited included
    broken: tuple[Work, ...]  # existing work that would stop
    unworkable: tuple[str, ...]  # planned work that lacks permissions even after the change
    paths_are_minimum: bool

    @property
    def added(self) -> float:
        return round(sum(r.gained for r in self.reach), 2)

    @property
    def removed(self) -> float:
        return round(sum(r.lost for r in self.reach), 2)


class ChangeLab:
    """Holds the 'before' picture, so many changes and variants can be compared with the same starting point."""

    def __init__(self, world: World, cfg: Config | None = None, policy: Callable[[dict], list] | None = None):
        self.world, self.cfg = world, cfg or Config()
        self.policy = policy  # judges the security gates; None means the built-in rules
        self.authority = effective_authority(world)
        self.graph = attack_graph(world, self.authority, cfg)
        self.work = [w for w in legitimate_work(world, self.cfg) if all(p in self.authority[who] for who, p in w.needs)]

    def impact(self, change: Change) -> Impact:
        check_change(self.world, change, self.cfg)
        after = apply_change(self.world, change)
        authority = effective_authority(after)
        graph = attack_graph(after, authority, self.cfg)
        new = {n.id for n in change.nodes}
        reach, exposed, cut = self._reach(after, graph, new)
        unapproved = tuple(sorted(
            (Unapproved(who, p, perm_weight(after, p, self.cfg), held.chain)
             for who, perms in authority.items() for p, held in perms.items()
             if p not in self.authority.get(who, {}) and not approvals_for(after, who, p)),
            key=lambda u: (-u.weight, u.identity, u.perm)))
        return Impact(
            change, tuple(n.id for n in change.nodes if n.is_identity),
            tuple(n.id for n in change.nodes if not n.is_identity), _stated_links(change),
            _control_links(self.graph, graph), reach, self._touched(change, new), tuple(sorted(exposed - new)),
            unapproved,
            tuple(w for w in self.work if any(p not in authority[who] for who, p in w.needs)),
            tuple(w.name for w in change.workflows if any(s.perm not in authority[s.principal] for s in w.steps)), cut)

    def _reach(self, after: World, graph: nx.DiGraph, new: set[str]):
        """Rehearse a breach of every identity whose position could have changed.

        Someone's position changes only if they can stand at the start of an arrow that was added or removed.
        Skipping everybody else gives the same answer in less time; a test compares it with the full calculation.
        """
        added = {a for a, b in graph.edges if not self.graph.has_edge(a, b)}
        gone = {a for a, b in self.graph.edges if not graph.has_edge(a, b)}
        out, exposed, cut = [], set(), False
        for n in after.nodes.values():
            start = f"{n.id}|control"
            if not n.is_identity or not (_stands_on(graph, start, added) or _stands_on(self.graph, start, gone)):
                continue
            old = (Rehearsal(n.id, (), (), (), {}, (), (), False) if n.id in new
                   else rehearse(self.world, n.id, self.cfg, graph=self.graph))
            now = rehearse(after, n.id, self.cfg, graph=graph)
            seen = {p.states for p in old.paths}
            paths = tuple(p for p in now.paths if p.states not in seen)
            if old.targets == now.targets and not paths and len(old.paths) == len(now.paths):
                continue
            cut = cut or old.truncated or now.truncated
            exposed |= {*now.direct, *now.indirect, *now.targets} - {*old.direct, *old.indirect, *old.targets}
            out.append(Reach(n.id, n.id in new, old.exposure, now.exposure,
                             tuple(t for t in now.targets if t not in old.targets), paths, self._weak_spots(graph, paths),
                             _more(old.targets, now.targets), _more(now.targets, old.targets)))
        out.sort(key=lambda r: (-r.rise, r.identity))
        return tuple(out), exposed, cut

    def _weak_spots(self, graph: nx.DiGraph, paths: tuple[Path, ...]) -> tuple[str, ...]:
        used = {graph[a][b]["perm"] for p in paths for a, b in pairwise(p.states) if "perm" in graph[a][b]}
        return tuple(sorted(f"{who} holds {perm}" for who, perm in used
                            if perm in self.authority.get(who, {}) and not approvals_for(self.world, who, perm)))

    def _touched(self, change: Change, new: set[str]) -> tuple[str, ...]:
        """Existing items the plan names, including those behind the records it removes."""
        w = self.world
        named = {x for link in _stated_links(change) for x in (link.source, link.target)}
        named |= {x for g in w.grants if g.id in change.removes for x in (g.principal, g.perm.resource)}
        named |= {x for d in w.delegations if d.id in change.removes for x in (d.parent, d.child)}
        named |= {c.subject for c in w.credentials if c.id in change.removes}
        return tuple(sorted(named - new))


def _more(before: dict[str, float], after: dict[str, float]) -> float:
    return round(sum(max(0.0, value - before.get(target, 0.0)) for target, value in after.items()), 2)


def _stands_on(graph: nx.DiGraph, start: str, states: set[str]) -> bool:
    return bool(states) and start in graph and (start in states or not states.isdisjoint(nx.descendants(graph, start)))


def _stated_links(change: Change) -> tuple[Link, ...]:
    links = [Link(g.principal, g.perm.resource, "has_access", g.perm.action) for g in change.grants]
    links += [Link(d.parent, d.child, "delegates_to",
                   "everything the parent holds" if d.mode == "passthrough" else ", ".join(sorted(map(str, d.scope))))
              for d in change.delegations]
    links += [Link(c.stored_in, c.subject, "stores_secret_of", c.id) for c in change.credentials if c.stored_in]
    links += [Link(d.source, d.target, "depends_on", "needs this to work") for d in change.dependencies]
    links += [Link(n.id, n.runs_as, "runs_as", "runs as this account") for n in change.nodes if n.runs_as]
    links += [Link(n.vendor, n.id, "operates", "the vendor uses this account") for n in change.nodes if n.vendor]
    return tuple(links)


def _control_links(before: nx.DiGraph, after: nx.DiGraph) -> tuple[Link, ...]:
    out = set()
    for a, b, info in after.edges(data=True):
        if info["rule"] in CONTROL and not before.has_edge(a, b):
            source, target = place(a)[0], place(b)[0]
            out.add(Link(source, target, info["rule"], CONTROL[info["rule"]].format(a=source, b=target)))
    return tuple(sorted(out, key=lambda x: (x.kind, x.source, x.target)))
