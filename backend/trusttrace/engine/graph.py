"""The trust graph on any date, and what changed between two dates.

Every edge says how we know about it: declared in the registry, observed in the logs, or only inferred.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime

from ..domain import Change, Event, Grant, Node, World
from .discovery import Discovery

CLASSIFICATION = {"declared": "confirmed", "observed": "confirmed", "inferred": "inferred", "planned": "hypothetical"}


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    kind: str  # owns, delegates_to, runs_as, holds_secret_of, depends_on, has_access, possible_link
    status: str  # declared, observed, inferred or planned
    since: datetime  # first observed: on record or in the logs from this moment
    detail: str
    evidence: tuple[str, ...] = ()
    confidence: float = 1.0
    last_seen: datetime | None = None  # last log line that shows it in use; None: on record, but never seen in use

    @property
    def classification(self) -> str:
        """Confirmed rests on a record or a log line, inferred is a deduction, hypothetical is only a plan."""
        return CLASSIFICATION[self.status]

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


def _owners(world: World, nodes: dict[str, Node], at: datetime) -> list[Edge]:
    """Who owned what on that date, read from the registry and its log of changes."""
    changes: dict[str, list[Event]] = defaultdict(list)
    for e in world.events:
        if e.type == "owner.changed" and e.success:
            changes[e.target].append(e)
    out = []
    for n in nodes.values():
        past = [e for e in changes[n.id] if e.ts <= at]
        later = [e for e in changes[n.id] if e.ts > at]
        if past:
            owner, since, proof = past[-1].actor, past[-1].ts, (n.id, past[-1].id)
        else:
            owner, since, proof = later[0].old_value if later else n.owner, n.created_at, (n.id,)
        if owner:
            out.append(Edge(owner, n.id, "owns", "declared", since, "is accountable for it", proof))
    return out


def planned_edges(changes: Iterable[tuple[str, Change]]) -> list[Edge]:
    """What projects want to add. Nothing of it exists, so it is never mixed into the graph unasked."""
    out = []
    for project, c in changes:
        proof, note = (project,), f"planned by {project}"
        out += [Edge(d.parent, d.child, "delegates_to", "planned", d.created_at, note, proof) for d in c.delegations]
        access: dict[tuple[str, str], list[Grant]] = defaultdict(list)
        for g in c.grants:
            access[(g.principal, g.perm.resource)].append(g)
        out += [Edge(who, what, "has_access", "planned", min(g.granted_at for g in gs),
                     f"{', '.join(sorted({g.perm.action for g in gs}))}, {note}", proof) for (who, what), gs in access.items()]
        out += [Edge(d.source, d.target, "depends_on", "planned", d.since, note, proof) for d in c.dependencies]
    return out


def graph_at(found: Discovery, at: datetime | None = None, planned: bool = False) -> TrustGraph:
    """What we now know existed on that date. An unregistered identity appears on the day the logs first show it."""
    w = found.world
    at = at or w.now
    nodes = {n.id: n for n in w.nodes.values() if n.created_at <= at}
    used: dict[tuple[str, str], datetime] = {}  # last contact between two items
    acted: dict[str, datetime] = {}
    when = {}
    for e in w.events:
        if e.ts > at:
            break
        when[e.id] = e.ts
        if e.success:
            acted[e.actor] = e.ts
            used[(e.actor, e.target)] = e.ts
    edges = [Edge(d.parent, d.child, "delegates_to", d.status, d.created_at, f"{d.mode} delegation", (d.id, *d.evidence),
                  last_seen=used.get((d.parent, d.child))) for d in w.delegations if d.active(at)]
    edges += _owners(w, nodes, at)
    edges += [Edge(n.id, n.runs_as, "runs_as", "declared", n.created_at, "runs as this account", (n.id,),
                   last_seen=acted.get(n.runs_as)) for n in nodes.values() if n.runs_as]
    edges += [Edge(c.stored_in, c.subject, "holds_secret_of", "declared", c.created_at, f"stores {c.id}", (c.id,))
              for c in w.credentials if c.stored_in and c.created_at <= at]
    edges += [Edge(d.source, d.target, "depends_on", "declared", d.since, "needs this to work", (d.id,))
              for d in w.dependencies if d.since <= at]
    access: dict[tuple[str, str, str], list[Grant]] = defaultdict(list)
    for g in w.grants:
        if g.active(at):
            access[(g.principal, g.perm.resource, g.basis)].append(g)
    edges += [Edge(who, what, "has_access", basis, min(g.granted_at for g in gs),
                   ", ".join(sorted({g.perm.action for g in gs})), tuple(g.id for g in gs),
                   last_seen=used.get((who, what))) for (who, what, basis), gs in access.items()]
    edges += [Edge(r.source, r.target, "possible_link", "inferred", r.first_seen, r.explanation, r.evidence, r.confidence,
                   max(when[i] for i in r.evidence if i in when))
              for r in found.hidden if r.status == "inferred" and r.first_seen <= at]
    if planned:
        edges += planned_edges((p.id, p.change) for p in w.projects)
        for p in w.projects:
            for n in p.change.nodes:
                nodes.setdefault(n.id, replace(n, status="planned"))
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
