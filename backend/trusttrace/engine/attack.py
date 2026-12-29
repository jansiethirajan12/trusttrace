"""REHEARSE: if this identity were compromised, what could be reached?

We build a map of attacker positions. "svc:x|control" means the attacker acts as svc:x;
"app:y|admin" means they have admin on app:y. Each arrow is a named rule saying how one position
leads to the next. A path means the PERMISSIONS allow it. It is not proof of an exploitable flaw.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

import networkx as nx

from ..config import Config
from ..domain import Perm, World
from .authority import Authority, effective_authority

RULES = {
    "use-permission": "a compromised identity can use every permission it effectively holds",
    "implied-access": "admin includes write, and write includes read",
    "runtime-takeover": "admin or deploy on an application gives control of the account it runs as",
    "stored-secrets": "admin on an application exposes the credentials stored inside it",
    "instruct-agent": "a compromised parent agent can give instructions to its sub-agents",
    "service-disruption": "write access to an application can disrupt the business services that need it",
}
IMPLIED = {"admin": "write", "deploy": "write", "write": "read"}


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
            n = s.split("|")[0]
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
    truncated: bool  # True if the path limit was hit, so counts are a minimum

    @property
    def exposure(self) -> float:
        return round(sum(self.targets.values()), 2)


def attack_graph(world: World, authority: Authority | None = None) -> nx.DiGraph:
    authority = authority or effective_authority(world)
    g = nx.DiGraph()

    def arrow(a: str, b: str, rule: str, **info) -> None:
        g.add_edge(a, b, rule=rule, **info)

    for who, perms in authority.items():
        for perm in perms:
            arrow(f"{who}|control", f"{perm.resource}|{perm.action}", "use-permission",
                  perm=(who, perm), gated=(who, perm) in world.gated)
    for n in world.nodes.values():
        if n.type in ("application", "data_asset"):
            for strong, weak in IMPLIED.items():
                arrow(f"{n.id}|{strong}", f"{n.id}|{weak}", "implied-access")
        if n.runs_as and n.runs_as not in world.disabled:
            for action in ("admin", "deploy"):
                arrow(f"{n.id}|{action}", f"{n.runs_as}|control", "runtime-takeover")
    for c in world.credentials:
        if c.stored_in and c.subject not in world.disabled:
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
    node_id, position = state.split("|")
    node = world.nodes[node_id]
    if node.data_class in ("confidential", "restricted") and position == "read":
        return cfg.data_weight[node.data_class]
    if node.type == "business_service" and node.criticality >= cfg.critical_service_level:
        return float(node.criticality)
    return 0.0


def rehearse(world: World, identity: str, cfg: Config | None = None, with_paths: bool = True,
             graph: nx.DiGraph | None = None) -> Rehearsal:
    """Pass `graph` (from attack_graph) when rehearsing many identities in the same world, to build it only once."""
    cfg = cfg or Config()
    empty = Rehearsal(identity, (), (), (), {}, (), (), False)
    if identity in world.disabled:
        return empty
    g, start = graph if graph is not None else attack_graph(world), f"{identity}|control"
    if start not in g:
        return empty
    reachable = nx.descendants(g, start)
    open_graph = nx.subgraph_view(g, filter_edge=lambda a, b: not g[a][b].get("gated"))
    ungated = nx.descendants(open_graph, start)

    targets: dict[str, float] = {}
    gated = []
    for state in sorted(reachable):
        if value := target_value(world, state, cfg):
            name = state.split("|")[0]
            if state not in ungated:
                value *= 1 - cfg.approval_credit
                gated.append(name)
            targets[name] = value

    def systems(states) -> set[str]:
        return {s.split("|")[0] for s in states if world.nodes[s.split("|")[0]].type in ("application", "data_asset")}

    direct = systems(g.successors(start))
    paths, truncated = _paths(world, g, start, reachable, cfg) if with_paths else ((), False)
    return Rehearsal(
        identity, tuple(sorted(direct)), tuple(sorted(systems(reachable) - direct)),
        tuple(sorted(s.split("|")[0] for s in reachable if s.endswith("|control"))),
        targets, tuple(gated), paths, truncated)


def _paths(world: World, g: nx.DiGraph, start: str, reachable: set[str], cfg: Config):
    goals = {s for s in reachable if target_value(world, s, cfg)}
    # Only walk through positions that can still lead to a goal
    useful = set(goals) | {start}
    back = g.reverse(copy=False)
    for goal in goals:
        useful |= nx.descendants(back, goal)
    sub = g.subgraph(useful & (reachable | {start}))
    found: list[Path] = []
    for states in nx.all_simple_paths(sub, start, goals, cutoff=cfg.max_path_steps):
        if len(found) >= cfg.max_paths:
            return tuple(found), True
        edges = [g[a][b] for a, b in pairwise(states)]
        found.append(Path(tuple(states), tuple(e["rule"] for e in edges), states[-1].split("|")[0],
                          any(e.get("gated") for e in edges)))
    found.sort(key=lambda p: (len(p.nodes), p.states))
    return tuple(found), False


def compete(world: World, result: Rehearsal, cfg: Config | None = None) -> dict[str, Path | None]:
    """ATTACK PATH COMPETITION: the most notable path under five different definitions of "worst"."""
    cfg = cfg or Config()
    if not result.paths:
        return {}

    def steps(p: Path) -> int:
        return len(p.nodes)

    def privilege(p: Path) -> float:
        return sum(cfg.action_weight.get(s.split("|")[1], 0) for s in p.states)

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


def permissions_on_paths(world: World, result: Rehearsal) -> set[tuple[str, Perm]]:
    g = attack_graph(world)
    return {g[a][b]["perm"] for p in result.paths for a, b in pairwise(p.states) if "perm" in g[a][b]}
