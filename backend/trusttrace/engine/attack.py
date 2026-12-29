"""REHEARSE: if this identity were compromised, what could be reached?

We build a map of attacker positions. "svc:x|control" means the attacker acts as svc:x;
"app:y|admin" means they have admin on app:y. Each arrow is a named rule saying how one position
leads to the next. A path means the PERMISSIONS allow it. It is not proof of an exploitable flaw.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from itertools import islice, pairwise

import networkx as nx

from ..config import Config
from ..domain import Credential, Perm, World
from .authority import Authority, effective_authority

RULES = {
    "use-permission": "a compromised identity can use every permission it effectively holds",
    "implied-access": "admin includes write, and write includes read",
    "runtime-takeover": "admin or deploy on an application gives control of the account it runs as",
    "stored-secrets": "admin on an application exposes the credentials stored inside it",
    "instruct-agent": "a compromised parent agent can give instructions to its sub-agents",
    "service-disruption": "write access to an application can disrupt the business services that need it",
}
SPECIAL = ("control", "disrupted")  # words of our own, see position()
IMPLIED = {"admin": "write", "deploy": "write", "write": "read"}


def position(resource: str, action: str) -> str:
    """Names come from logs, so somebody else chooses them. They must not be able to imitate our own signs or words."""
    held = f"{action} (permission)" if action in SPECIAL else action
    return f"{resource}|{held.replace('%', '%25').replace('|', '%7C')}"


def place(state: str) -> tuple[str, str]:
    """The opposite: which system or identity, and what is held there."""
    where, _, held = state.rpartition("|")
    return where, held


@dataclass(frozen=True)
class Path:
    states: tuple[str, ...]
    rules: tuple[str, ...]
    target: str
    gated: bool  # a human approval stands somewhere on this path

    @property
    def nodes(self) -> list[str]:
        """The path in readable form: each identity or system once."""
        out: list[str] = []
        for s in self.states:
            n = place(s)[0]
            if not out or out[-1] != n:
                out.append(n)
        return out


@dataclass(frozen=True)
class Rehearsal:
    source: str
    direct: tuple[str, ...]  # systems the identity can touch itself
    indirect: tuple[str, ...]  # systems reached only through takeovers
    identities: tuple[str, ...]  # other identities the attacker could become
    targets: dict[str, float]  # sensitive target -> exposure value
    gated_targets: tuple[str, ...]
    paths: tuple[Path, ...]
    truncated: bool  # True if max_paths was hit, so counts are a minimum. Routes longer than max_path_steps are not listed
    downstream: tuple[tuple[str, int], ...] = ()  # what depends on something the attacker can change, and how many steps away

    @property
    def exposure(self) -> float:
        return round(sum(self.targets.values()), 2)


def still_works(world: World, c: Credential) -> bool:
    """An end date alone proves nothing: some systems never check it. The logs show whether this one was accepted later."""
    return c.expires_at is None or world.now < c.expires_at or any(
        e.credential == c.id and e.success and e.ts >= c.expires_at for e in world.events)


def attack_graph(world: World, authority: Authority | None = None, cfg: Config | None = None) -> nx.DiGraph:
    authority = authority if authority is not None else effective_authority(world)
    off = frozenset(cfg.attack_rules_off if cfg else ())
    if unknown := off - RULES.keys():
        raise ValueError(f"unknown attack rules: {', '.join(sorted(unknown))}")
    g = nx.DiGraph()

    def arrow(a: str, b: str, rule: str, **info) -> None:
        if rule not in off:
            g.add_edge(a, b, rule=rule, **info)

    for who, perms in authority.items():
        for perm in perms:
            arrow(f"{who}|control", position(*perm), "use-permission",
                  perm=(who, perm), gated=(who, perm) in world.gated)
    for n in world.nodes.values():
        if n.type in ("application", "data_asset"):
            for strong, weak in IMPLIED.items():
                arrow(f"{n.id}|{strong}", f"{n.id}|{weak}", "implied-access")
        if n.runs_as and n.runs_as not in world.disabled:
            for action in ("admin", "deploy"):
                arrow(f"{n.id}|{action}", f"{n.runs_as}|control", "runtime-takeover")
    for c in world.credentials:
        if c.stored_in and c.subject not in world.disabled and still_works(world, c):
            arrow(f"{c.stored_in}|admin", f"{c.subject}|control", "stored-secrets")
    for d in world.delegations:
        if d.active(world.now) and not {d.parent, d.child} & world.disabled:
            arrow(f"{d.parent}|control", f"{d.child}|control", "instruct-agent", delegation=d.id)
    for d in world.dependencies:
        if world.nodes[d.source].type == "business_service":
            arrow(f"{d.target}|write", f"{d.source}|disrupted", "service-disruption")
    return g


def target_value(world: World, state: str, cfg: Config) -> float:
    """How much we care if the attacker reaches this position. Zero means it is not a sensitive target."""
    node_id, held = place(state)
    node = world.nodes[node_id]
    if node.data_class in ("confidential", "restricted") and held == "read":
        return cfg.data_weight[node.data_class]
    if node.type == "business_service" and held == "disrupted" and node.criticality >= cfg.critical_service_level:
        return float(node.criticality)
    return 0.0


def rehearse(world: World, identity: str, cfg: Config | None = None, with_paths: bool = True,
             graph: nx.DiGraph | None = None) -> Rehearsal:
    """Pass `graph` (from attack_graph) when rehearsing many identities in the same world, to build it only once."""
    cfg = cfg or Config()
    empty = Rehearsal(identity, (), (), (), {}, (), (), False)
    if identity in world.disabled:
        return empty
    g, start = graph if graph is not None else attack_graph(world, cfg=cfg), f"{identity}|control"
    if start not in g:
        return empty
    reachable = nx.descendants(g, start)
    open_graph = nx.subgraph_view(g, filter_edge=lambda a, b: not g[a][b].get("gated"))
    ungated = nx.descendants(open_graph, start)

    targets: dict[str, float] = {}
    gated = []
    for state in sorted(reachable):
        if value := target_value(world, state, cfg):
            name = place(state)[0]
            if state not in ungated:
                value *= 1 - cfg.approval_credit
                gated.append(name)
            targets[name] = value

    def systems(states) -> set[str]:
        return {place(s)[0] for s in states if world.nodes[place(s)[0]].type in ("application", "data_asset")}

    direct = systems(g.successors(start))
    paths, truncated = _paths(world, g, start, reachable, cfg) if with_paths else ((), False)
    return Rehearsal(
        identity, tuple(sorted(direct)), tuple(sorted(systems(reachable) - direct)),
        tuple(sorted(place(s)[0] for s in reachable if s.endswith("|control"))),
        targets, tuple(gated), paths, truncated, _downstream(world, reachable))


def _downstream(world: World, reachable: set[str]) -> tuple[tuple[str, int], ...]:
    """Follows the declared dependencies backwards from everything the attacker can change. It does not add to the exposure."""
    needed_by: dict[str, list[str]] = defaultdict(list)
    for d in world.dependencies:
        needed_by[d.target].append(d.source)
    steps = {place(s)[0]: 0 for s in reachable if s.endswith("|write")}
    queue = deque(steps)
    while queue:
        for user in needed_by[here := queue.popleft()]:
            if user not in steps:
                steps[user] = steps[here] + 1
                queue.append(user)
    return tuple(sorted(((n, k) for n, k in steps.items() if k), key=lambda x: (x[1], x[0])))


@dataclass(frozen=True)
class ContainmentPoint:
    """A position that EVERY route to these targets passes. Close it, and all of them are out of reach."""

    state: str
    protects: tuple[str, ...]
    removes: float  # exposure


def containment_points(world: World, identity: str, cfg: Config | None = None,
                       graph: nx.DiGraph | None = None) -> list[ContainmentPoint]:
    """Uses dominators, a standard idea from graph theory. Unlike counting routes, this is exact and has no limit."""
    cfg = cfg or Config()
    g, start = graph if graph is not None else attack_graph(world, cfg=cfg), f"{identity}|control"
    if start not in g or identity in world.disabled:
        return []
    result = rehearse(world, identity, cfg, with_paths=False, graph=g)
    before = nx.immediate_dominators(g, start)
    protects: dict[str, list[str]] = defaultdict(list)
    for state in before:
        if state == start or not target_value(world, state, cfg):
            continue
        at = before[state]
        while at not in (start, None):
            protects[at].append(place(state)[0])
            at = before[at]
    near = nx.single_source_shortest_path_length(g, start)
    points = [ContainmentPoint(s, tuple(sorted(t)), round(sum(result.targets[x] for x in t), 2)) for s, t in protects.items()]
    return sorted(points, key=lambda p: (-p.removes, near[p.state], p.state))


def _paths(world: World, g: nx.DiGraph, start: str, reachable: set[str], cfg: Config):
    goals = {s for s in reachable if target_value(world, s, cfg)}
    sub = _towards(g, start, goals, reachable)
    listed = [tuple(p) for p in islice(nx.all_simple_paths(sub, start, goals, cutoff=cfg.max_path_steps), cfg.max_paths + 1)]
    truncated = len(listed) > cfg.max_paths
    chosen = set(listed[:cfg.max_paths])
    # The limits must not hide a target, nor the shortest way to it. So those routes are looked up directly
    if truncated or {p[-1] for p in chosen} != goals:
        truncated = True
        nearest = nx.single_source_shortest_path(sub, start)
        chosen |= {tuple(nearest[goal]) for goal in goals}
    found = []
    for states in chosen:
        edges = [g[a][b] for a, b in pairwise(states)]
        found.append(Path(states, tuple(e["rule"] for e in edges), place(states[-1])[0],
                          any(e.get("gated") for e in edges)))
    return tuple(sorted(found, key=lambda p: (len(p.nodes), p.states))), truncated


def _towards(g: nx.DiGraph, start: str, goals: set[str], reachable: set[str]) -> nx.DiGraph:
    """Only the positions that the attacker can reach and that can still lead to a goal."""
    useful, back = set(goals) | {start}, g.reverse(copy=False)
    for goal in goals:
        useful |= nx.descendants(back, goal)
    return g.subgraph(useful & (reachable | {start}))


def compete(world: World, result: Rehearsal, cfg: Config | None = None) -> dict[str, Path | None]:
    """ATTACK PATH COMPETITION: the most notable path under five different definitions of "worst"."""
    cfg = cfg or Config()
    if not result.paths:
        return {}

    def steps(p: Path) -> int:
        return len(p.nodes)

    def privilege(p: Path) -> float:
        return sum(cfg.action_weight.get(place(s)[1], 0) for s in p.states)

    def visibility(p: Path) -> float:
        seen = [world.nodes[n].monitored for n in p.nodes if world.nodes[n].is_identity]
        return sum(seen) / len(seen)

    vendor = [p for p in result.paths if any(world.nodes[n].vendor for n in p.nodes)]
    return {
        "shortest": min(result.paths, key=steps),
        "highest impact": min(result.paths, key=lambda p: (-result.targets[p.target], steps(p))),
        "highest privilege": min(result.paths, key=lambda p: (-privilege(p), steps(p))),
        "least monitored": min(result.paths, key=lambda p: (visibility(p), steps(p))),
        "through a third party": min(vendor, key=steps) if vendor else None,
    }


def permissions_on_paths(world: World, result: Rehearsal, cfg: Config | None = None) -> set[tuple[str, Perm]]:
    """Read from the graph, not from the listed routes: that list has a limit, and a fix must not be missed because of it."""
    cfg = cfg or Config()
    g, start = attack_graph(world, cfg=cfg), f"{result.source}|control"
    if not result.targets or start not in g:
        return set()
    reachable = nx.descendants(g, start)
    sub = _towards(g, start, {s for s in reachable if target_value(world, s, cfg)}, reachable)
    return {perm for _, _, perm in sub.edges(data="perm") if perm}
