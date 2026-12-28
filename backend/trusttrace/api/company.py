"""Read-only views of the company: the graph, each identity's authority, drift, debt and the evidence behind them."""

from __future__ import annotations

from dataclasses import fields
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..domain import Perm
from ..engine.authority import authority_inflation, trace_lineage
from ..engine.history import timeline
from .analysis import Analysis, current
from .guard import need

router = APIRouter(dependencies=[Depends(need("view"))], tags=["company"])
Now = Annotated[Analysis, Depends(current)]


class IdentityRow(BaseModel):
    id: str
    type: str
    owner: str | None
    status: str
    registered: bool
    permissions: int
    unapproved_share: float
    drift: float
    pattern: str
    trust_debt: float


class Overview(BaseModel):
    snapshot: str
    as_of: datetime
    identities: int
    unregistered: int
    hidden_links: int
    drift_alerts: int
    trust_debt: float


class GraphNode(BaseModel):
    id: str
    type: str
    name: str
    registered: bool
    status: str
    criticality: int
    data_class: str | None
    drift: float


class GraphEdge(BaseModel):
    source: str
    target: str
    kind: Literal["delegates_to", "runs_as", "depends_on", "has_access", "possible_link"]
    status: Literal["declared", "observed", "inferred"]
    confidence: float
    detail: str
    evidence: list[str]


class Graph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


def permission(resource: str, action: str) -> Perm:
    return Perm(resource, action)


def _drift(a: Analysis, id: str) -> float:
    return a.stories[id].now.score if id in a.stories else 0.0


def _row(a: Analysis, id: str) -> IdentityRow:
    n = a.world.nodes[id]
    return IdentityRow(
        id=id, type=n.type, owner=n.owner, status=n.status, registered=n.registered,
        permissions=len(a.authority.get(id, {})), drift=_drift(a, id),
        unapproved_share=round(authority_inflation(a.world, id, a.authority, a.cfg).share, 3) if id in a.authority else 0,
        pattern=a.stories[id].pattern if id in a.stories else "quiet", trust_debt=a.debt.of(id, a.world.now))


@router.get("/overview")
def overview(a: Now) -> Overview:
    people = [n for n in a.world.nodes.values() if n.is_identity]
    return Overview(
        snapshot=a.label, as_of=a.world.now, identities=len(people), unregistered=sum(not n.registered for n in people),
        hidden_links=len(a.found.hidden), trust_debt=a.debt.total(a.world.now),
        drift_alerts=sum(h.now.score >= a.cfg.drift_alert for h in a.stories.values()))


@router.get("/graph")
def graph(a: Now) -> Graph:
    """Everything the Trust Universe screen draws. Every edge says whether it is declared, observed or inferred."""
    w, now = a.world, a.world.now
    edges = [GraphEdge(source=d.parent, target=d.child, kind="delegates_to", status=d.status, confidence=1,
                       detail=f"{d.mode} delegation", evidence=[d.id, *d.evidence]) for d in w.delegations if d.active(now)]
    edges += [GraphEdge(source=n.id, target=n.runs_as, kind="runs_as", status="declared", confidence=1,
                        detail="runs as this account", evidence=[]) for n in w.nodes.values() if n.runs_as]
    edges += [GraphEdge(source=d.source, target=d.target, kind="depends_on", status="declared", confidence=1,
                        detail="needs this to work", evidence=[]) for d in w.dependencies]
    access: dict[tuple[str, str, str], list] = {}
    for g in w.grants:
        if g.active(now):
            access.setdefault((g.principal, g.perm.resource, g.basis), []).append(g)
    edges += [GraphEdge(source=who, target=what, kind="has_access", status=basis, confidence=1,
                        detail=", ".join(sorted({g.perm.action for g in gs})), evidence=[g.id for g in gs])
              for (who, what, basis), gs in access.items()]
    edges += [GraphEdge(source=r.source, target=r.target, kind="possible_link", status="inferred",
                        confidence=r.confidence, detail=r.explanation, evidence=list(r.evidence))
              for r in a.found.hidden if r.status == "inferred"]
    return Graph(edges=edges, nodes=[
        GraphNode(id=n.id, type=n.type, name=n.name, registered=n.registered, status=n.status,
                  criticality=n.criticality, data_class=n.data_class, drift=_drift(a, n.id)) for n in w.nodes.values()])


@router.get("/issues")
def issues(a: Now) -> list[dict]:
    return [{"rule": i.rule, "identity": i.subject, "detail": i.detail, "evidence": i.evidence} for i in a.found.issues]


@router.get("/identities")
def identities(a: Now) -> list[IdentityRow]:
    """Worst drift first."""
    return sorted((_row(a, n.id) for n in a.world.nodes.values() if n.is_identity), key=lambda r: (-r.drift, r.id))


@router.get("/identities/{id}")
def identity(id: str, a: Now) -> dict:
    n = a.world.nodes[a.identity(id)]
    return {**_row(a, id).model_dump(), "name": n.name, "purpose": n.purpose, "created_at": n.created_at,
            "issues": [{"rule": i.rule, "detail": i.detail, "evidence": i.evidence}
                       for i in a.found.issues if i.subject == id]}


@router.get("/identities/{id}/authority")
def authority(id: str, a: Now) -> dict:
    """Authority DNA: every permission this identity really has, how it got there, and whether anyone approved it."""
    held = a.authority.get(a.identity(id), {})
    inflation = authority_inflation(a.world, id, a.authority, a.cfg)
    unapproved = dict(inflation.excess)
    return {
        "identity": id, "unapproved_share": round(inflation.share, 3),
        "approved_weight": inflation.approved, "unapproved_weight": inflation.unapproved,
        "permissions": [{"resource": p.resource, "action": p.action, "approved": p not in unapproved,
                         "unapproved_weight": unapproved.get(p, 0), "chain": h.chain, "basis": h.basis}
                        for p, h in sorted(held.items())]}


@router.get("/identities/{id}/lineage")
def lineage(id: str, a: Now, perm: Annotated[Perm, Depends(permission)]) -> dict:
    """The full story of one permission, step by step from its origin."""
    x = trace_lineage(a.world, a.identity(id), perm, a.authority)
    if x is None:
        raise HTTPException(404, f"{id} does not hold {perm}")
    return {"identity": id, "permission": str(perm), "accountable_human": x.origin,
            "chain": [{"identity": who, "approval": approval} for who, approval in x.approvals],
            "approval_lost_at": x.approval_lost_at, "times_used": x.times_used, "evidence": x.evidence}


@router.get("/identities/{id}/drift")
def drift(id: str, a: Now) -> dict:
    h = a.stories.get(a.identity(id))
    if h is None:
        return {"identity": id, "score": 0, "pattern": "quiet", "alert_line": a.cfg.drift_alert, "by_dimension": {},
                "first_alert": None, "history": [], "timeline": []}
    return {"identity": id, "score": h.now.score, "pattern": h.pattern, "alert_line": a.cfg.drift_alert,
            "by_dimension": h.now.parts, "first_alert": h.first_alert,
            "history": [{"date": when, "score": score} for when, score in h.points],
            "timeline": [{"date": s.start, "dimension": s.dimension, "rule": s.kind, "detail": s.detail,
                          "confidence": s.confidence, "evidence": s.evidence} for s in timeline(a.signals[id])]}


@router.get("/debt")
def debt(a: Now) -> dict:
    now = a.world.now
    return {"total": a.debt.total(now), "unit": "points, not money", "fix_first": [
        {"identity": p.item.identity, "problem": p.item.kind, "detail": p.item.detail, "open_since": p.item.opened,
         "saves": p.saves, "evidence": p.item.evidence} for p in a.debt.payoffs(now)[:20]]}


@router.get("/evidence/{id}")
def evidence(id: str, a: Now) -> dict:
    """Any evidence id shown elsewhere can be opened here, so every claim can be checked at its source."""
    if id not in a.records:
        raise HTTPException(404, f"no record called {id}")
    kind, record = a.records[id]

    def plain(value):
        if isinstance(value, Perm):
            return str(value)
        return sorted(str(v) for v in value) if isinstance(value, frozenset) else value

    return {"kind": kind, **{f.name: plain(getattr(record, f.name)) for f in fields(record)}}
