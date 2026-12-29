"""The trust graph on any date, and what changed between two dates.

Every edge says how we know about it: declared in the registry, observed in the logs, or only inferred.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from ..domain import Grant, Node
from .discovery import Discovery


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    kind: str  # delegates_to, runs_as, depends_on, has_access, possible_link
    status: str  # declared, observed or inferred
    since: datetime
    detail: str
    evidence: tuple[str, ...] = ()
    confidence: float = 1.0

    @property
    def key(self) -> tuple[str, str, str]:
        return self.source, self.target, self.kind


@dataclass(frozen=True)
class TrustGraph:
    at: datetime
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]


@dataclass(frozen=True)
class GraphChanges:
    new_nodes: tuple[str, ...]
    new_edges: tuple[Edge, ...]
    gone_edges: tuple[Edge, ...]
    changed_edges: tuple[Edge, ...]  # the same connection, but it now allows something else


def graph_at(found: Discovery, at: datetime | None = None) -> TrustGraph:
    """What we now know existed on that date. An unregistered identity appears on the day the logs first show it."""
    w = found.world
    at = at or w.now
    nodes = {n.id: n for n in w.nodes.values() if n.created_at <= at}
    edges = [Edge(d.parent, d.child, "delegates_to", d.status, d.created_at, f"{d.mode} delegation", (d.id, *d.evidence))
             for d in w.delegations if d.active(at)]
    edges += [Edge(n.id, n.runs_as, "runs_as", "declared", n.created_at, "runs as this account")
              for n in nodes.values() if n.runs_as]
    edges += [Edge(d.source, d.target, "depends_on", "declared", d.since, "needs this to work")
              for d in w.dependencies if d.since <= at]
    access: dict[tuple[str, str, str], list[Grant]] = defaultdict(list)
    for g in w.grants:
        if g.active(at):
            access[(g.principal, g.perm.resource, g.basis)].append(g)
    edges += [Edge(who, what, "has_access", basis, min(g.granted_at for g in gs),
                   ", ".join(sorted({g.perm.action for g in gs})), tuple(g.id for g in gs))
              for (who, what, basis), gs in access.items()]
    edges += [Edge(r.source, r.target, "possible_link", "inferred", r.first_seen, r.explanation, r.evidence, r.confidence)
              for r in found.hidden if r.status == "inferred" and r.first_seen <= at]
    # Records can mention something before its own start date; an edge is only drawn when both ends exist
    return TrustGraph(at, tuple(nodes.values()), tuple(e for e in edges if e.source in nodes and e.target in nodes))


def compare(before: TrustGraph, after: TrustGraph) -> GraphChanges:
    def by_key(graph: TrustGraph) -> dict[tuple, Edge]:
        return {(*e.key, e.status): e for e in graph.edges}

    old, new = by_key(before), by_key(after)
    known = {n.id for n in before.nodes}
    return GraphChanges(
        new_nodes=tuple(n.id for n in after.nodes if n.id not in known),
        new_edges=tuple(e for k, e in new.items() if k not in old),
        gone_edges=tuple(e for k, e in old.items() if k not in new),
        changed_edges=tuple(e for k, e in new.items() if k in old and set(e.evidence) != set(old[k].evidence)))
