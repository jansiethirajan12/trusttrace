"""Read-only views of the company: the graph, each identity's authority, drift, debt and the evidence behind them."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel

from ..domain import Perm
from ..engine.attack import still_works
from ..engine.attenuation import DelegationCheck, check_delegations
from ..engine.authority import authority_inflation, trace_lineage
from ..engine.behaviour import compare_behaviour
from ..engine.capability import capabilities
from ..engine.detections import RULES, Detection
from ..engine.graph import Edge, compare, graph_at
from ..engine.history import timeline
from ..engine.records import story
from ..engine.remediation import credentials_of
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
    records_begin: datetime
    identities: int
    unregistered: int
    hidden_links: int
    drift_alerts: int
    trust_debt: float
    alert_line: float  # drift score from which an identity counts as an alert
    detections: dict[str, int]  # by severity


class GraphNode(BaseModel):
    id: str
    type: str
    name: str
    owner: str | None
    registered: bool
    status: str
    criticality: int
    data_class: str | None
    drift: float


class GraphEdge(BaseModel):
    source: str
    target: str
    kind: Literal["owns", "delegates_to", "runs_as", "holds_secret_of", "depends_on", "has_access", "possible_link"]
    status: Literal["declared", "observed", "inferred", "planned"]
    classification: Literal["confirmed", "inferred", "hypothetical"]
    confidence: float
    since: datetime  # first observed
    last_seen: datetime | None  # last observed in use; empty if no log line shows it
    detail: str
    evidence: list[str]


class Graph(BaseModel):
    at: datetime
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class Changes(BaseModel):
    since: datetime
    until: datetime
    new_nodes: list[str]
    new_edges: list[GraphEdge]
    gone_edges: list[GraphEdge]
    changed_edges: list[GraphEdge]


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
    """The company in a few numbers."""
    people = [n for n in a.world.nodes.values() if n.is_identity]
    return Overview(
        snapshot=a.label, as_of=a.world.now, records_begin=min((e.since for e in graph_at(a.found).edges), default=a.world.now),
        identities=len(people), unregistered=sum(not n.registered for n in people),
        hidden_links=len(a.found.hidden), trust_debt=a.debt.total(a.world.now),
        alert_line=a.cfg.drift_alert,
        detections={s: sum(d.severity == s for d in a.detections) for s in ("high", "medium", "low")},
        drift_alerts=sum(h.now.score >= a.cfg.drift_alert for h in a.stories.values()))


def _edge(e: Edge) -> GraphEdge:
    return GraphEdge(source=e.source, target=e.target, kind=e.kind, status=e.status, classification=e.classification,
                     confidence=e.confidence, since=e.since, last_seen=e.last_seen, detail=e.detail, evidence=list(e.evidence))


def known_date(a: Analysis, when: datetime) -> datetime:
    if when > a.world.now:
        raise HTTPException(422, f"this company is only known up to {a.world.now:%Y-%m-%d}")
    return when


@router.get("/graph")
def graph(a: Now, at: AwareDatetime | None = None, planned: bool = False) -> Graph:
    """Everything the Trust Universe screen draws, today or on an earlier date. The drift scores are always today's.

    With `planned`, it also contains what projects want to add. Those items are marked: nothing of them exists."""
    seen = graph_at(a.found, known_date(a, at) if at else None, planned)
    return Graph(at=seen.at, edges=[_edge(e) for e in seen.edges], nodes=[
        GraphNode(id=n.id, type=n.type, name=n.name, owner=n.owner, registered=n.registered, criticality=n.criticality,
                  status="active" if n.retired_at and seen.at < n.retired_at else n.status,
                  data_class=n.data_class, drift=_drift(a, n.id)) for n in seen.nodes])


@router.get("/graph/changes")
def graph_changes(a: Now, since: AwareDatetime, until: AwareDatetime | None = None) -> Changes:
    """What appeared, disappeared or changed between two dates."""
    until = known_date(a, until) if until else a.world.now
    if since >= until:
        raise HTTPException(422, "the first date must be earlier than the second")
    c = compare(graph_at(a.found, since), graph_at(a.found, until))
    return Changes(since=since, until=until, new_nodes=list(c.new_nodes), new_edges=[_edge(e) for e in c.new_edges],
                   gone_edges=[_edge(e) for e in c.gone_edges], changed_edges=[_edge(e) for e in c.changed_edges])


class Issue(BaseModel):
    id: str
    rule: str
    title: str
    identity: str  # the subject; for unregistered applications it is the application
    detail: str
    severity: Literal["high", "medium", "low"]
    confidence: float  # how sure the evidence makes us, not how bad it is
    why: str
    affected: list[str]
    first_seen: datetime | None
    last_seen: datetime | None
    evidence: list[str]


def _issue(d: Detection) -> Issue:
    return Issue(id=d.id, identity=d.subject, title=RULES[d.rule], **{k: v for k, v in vars(d).items() if k != "subject"})


@router.get("/issues")
def issues(a: Now, rule: str | None = None, identity: str | None = None,
           severity: Literal["high", "medium", "low"] | None = None) -> list[Issue]:
    """Every problem that a rule detected, the most serious first, with its evidence and how sure it is.

    `identity` finds everything that affects this identity or application, not only what it causes."""
    if rule is not None and rule not in RULES:
        raise HTTPException(422, f"unknown rule. Choose from: {', '.join(RULES)}")
    return [_issue(d) for d in a.detections if rule in (None, d.rule) and severity in (None, d.severity)
            and (identity is None or identity in d.affected)]


class AffectedItem(BaseModel):
    id: str
    type: str
    is_identity: bool


class TimelineEntry(BaseModel):
    at: datetime
    record: str
    kind: str
    text: str


class IssueDetails(BaseModel):
    issue: Issue
    affected: list[AffectedItem]
    timeline: list[TimelineEntry]
    capabilities: list[str]  # business services that depend on something involved here


@router.get("/issues/{id}")
def issue(id: str, a: Now) -> IssueDetails:
    """One problem in full: the cited records in order of time, everything it touches, and what the business has at stake."""
    d = next((d for d in a.detections if d.id == id), None)
    if d is None:
        raise HTTPException(404, f"no problem with the id {id}")
    nodes = [a.world.nodes[i] for i in d.affected]
    return IssueDetails(
        issue=_issue(d), affected=[AffectedItem(id=n.id, type=n.type, is_identity=n.is_identity) for n in nodes],
        timeline=[TimelineEntry(**vars(m)) for m in story(a.world, d.evidence)],
        capabilities=list(dict.fromkeys(s.id for n in nodes if not n.is_identity for s in capabilities(a.world, n.id))))


class DelegationRow(BaseModel):
    id: str
    parent: str
    child: str
    mode: Literal["passthrough", "scoped"]
    status: Literal["declared", "observed"]
    since: datetime
    verdict: Literal["within limits", "excessive", "expands authority"]
    attenuates: bool  # the child gets strictly less than the parent has
    received: list[str]
    beyond_parent: list[str]
    unapproved: list[str]
    withheld: list[str]
    evidence: list[str]


def _delegation(c: DelegationCheck) -> DelegationRow:
    d, names = c.delegation, lambda perms: [str(p) for p in sorted(perms)]
    return DelegationRow(
        id=d.id, parent=d.parent, child=d.child, mode=d.mode, status=d.status, since=d.created_at, verdict=c.verdict,
        attenuates=c.attenuates, received=names(c.received), beyond_parent=names(c.beyond_parent),
        unapproved=names(c.unapproved), withheld=names(c.withheld), evidence=[d.id, *d.evidence])


@router.get("/delegations")
def delegations(a: Now, identity: str | None = None) -> list[DelegationRow]:
    """Who passed authority to whom, and whether each step hands on more than it may. The most serious first."""
    return [_delegation(c) for c in check_delegations(a.world, a.authority)
            if identity in (None, c.delegation.parent, c.delegation.child)]


@router.get("/identities")
def identities(a: Now, q: Annotated[str, Query(max_length=200)] = "", type: str | None = None,
               registered: bool | None = None, limit: Annotated[int, Query(ge=1, le=10_000)] = 10_000) -> list[IdentityRow]:
    """Search by part of the name, owner or purpose, by type, or for unregistered ones. Worst drift first."""
    wanted = q.strip().lower()
    found = [n for n in a.world.nodes.values() if n.is_identity and type in (None, n.type)
             and registered in (None, n.registered)
             and any(wanted in text.lower() for text in (n.id, n.owner or "", n.purpose))]
    return sorted((_row(a, n.id) for n in found), key=lambda r: (-r.drift, r.id))[:limit]


@router.get("/identities/{id}")
def identity(id: str, a: Now) -> dict:
    """One identity, and what is wrong with it."""
    n = a.world.nodes[a.identity(id)]
    return {**_row(a, id).model_dump(), "name": n.name, "purpose": n.purpose, "created_at": n.created_at,
            "credentials": [{"id": c.id, "created_at": c.created_at, "expires_at": c.expires_at, "stored_in": c.stored_in}
                            for c in a.world.credentials if c.subject == id],
            "issues": [_issue(d) for d in a.detections if d.subject == id]}


@router.get("/identities/{id}/instances")
def instances(id: str, a: Now) -> list[dict]:
    """The running copies of an agent, latest first. All of them share the agent's identity and power."""
    a.identity(id)
    seen = Counter(e.instance for e in a.world.events if e.actor == id and e.instance)
    listed = [{"id": i.id, "in_inventory": True, "host": i.host, "started_at": i.started_at, "ended_at": i.ended_at,
               "events": seen.pop(i.id, 0)} for i in a.world.instances if i.agent == id]
    strange = [{"id": i, "in_inventory": False, "host": None, "started_at": None, "ended_at": None, "events": n}
               for i, n in sorted(seen.items())]
    return strange + sorted(listed, key=lambda i: i["started_at"], reverse=True)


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
                         "unapproved_weight": unapproved.get(p, 0), "chain": h.chain, "basis": h.basis,
                         "data_class": a.world.nodes[p.resource].data_class}
                        for p, h in sorted(held.items())]}


@router.get("/identities/{id}/lineage")
def lineage(id: str, a: Now, perm: Annotated[Perm, Depends(permission)]) -> dict:
    """The full story of one permission, step by step from its origin."""
    x = trace_lineage(a.world, a.identity(id), perm, a.authority)
    if x is None:
        raise HTTPException(404, f"{id} does not hold {perm}")
    target = a.world.nodes[perm.resource]
    return {"identity": id, "permission": str(perm), "accountable_human": x.origin,
            "delegated_by": x.delegated_by, "how": "inherited" if x.held.inherited else "granted", "basis": x.held.basis,
            "credentials": x.credentials, "instances": x.instances, "other_sources": x.other_sources,
            "target": {"id": target.id, "type": target.type, "criticality": target.criticality,
                       "data_class": target.data_class},
            "capabilities": [{"id": s.id, "criticality": s.criticality} for s in capabilities(a.world, perm.resource)],
            "chain": [{"identity": who, "approval": approval} for who, approval in x.approvals],
            "approval_lost_at": x.approval_lost_at, "times_used": x.times_used, "evidence": x.evidence}


@router.get("/identities/{id}/drift")
def drift(id: str, a: Now) -> dict:
    """How far it has moved from what was approved, week by week."""
    h = a.stories.get(a.identity(id))
    if h is None:
        return {"identity": id, "score": 0, "pattern": "quiet", "alert_line": a.cfg.drift_alert, "by_dimension": {},
                "first_alert": None, "history": [], "timeline": []}
    return {"identity": id, "score": h.now.score, "pattern": h.pattern, "alert_line": a.cfg.drift_alert,
            "by_dimension": h.now.parts, "first_alert": h.first_alert,
            "history": [{"date": when, "score": score} for when, score in h.points],
            "timeline": [{"date": s.start, "resolved": s.solved, "dimension": s.dimension, "rule": s.kind, "detail": s.detail,
                          "confidence": s.confidence, "evidence": s.evidence} for s in timeline(a.signals[id])]}


@router.get("/identities/{id}/credentials")
def credentials(id: str, a: Now) -> list[dict]:
    """Its credentials: where they are stored, when last used, and who else works with them. Never the secret itself."""
    known, last, others = {c.id: c for c in a.world.credentials}, {}, defaultdict(set)
    for e in a.world.events:
        if e.credential:
            last[e.credential] = e.ts
            if e.actor != id:
                others[e.credential].add(e.actor)
    return [{"id": c, "registered": c in known, "created_at": known[c].created_at if c in known else None,
             "expires_at": known[c].expires_at if c in known else None, "stored_in": known[c].stored_in if c in known else None,
             "still_works": c not in known or still_works(a.world, known[c]), "last_used": last.get(c),
             "also_used_by": sorted(others[c])} for c in sorted(credentials_of(a.world, a.identity(id)))]


@router.get("/identities/{id}/behaviour")
def behaviour(id: str, a: Now) -> list[dict]:
    """What was approved for this identity next to what it holds and what it really did."""
    return [{"resource": u.perm.resource, "action": u.perm.action, "verdict": u.verdict, "times_used": u.times_used,
             "refused": u.refused, "last_used": u.last_used, "evidence": u.evidence}
            for u in compare_behaviour(a.world, a.identity(id), a.authority)]


@router.get("/debt")
def debt(a: Now) -> dict:
    """All trust debt: how it grew week by week, what it consists of, who carries it, and what is worth fixing first.
    `if_ignored` continues today's problems without adding new ones. It is a calculation, not a forecast."""
    now, begin = a.world.now, min((e.ts for e in a.world.events), default=a.world.now)
    weeks = [now - timedelta(days=7 * n) for n in range((now - begin).days // 7, -1, -1)]
    carried = sorted(((a.debt.of(i, now), i) for i in a.debt.by_identity), key=lambda x: (-x[0], x[1]))
    solved = [i for i in a.debt.items if i.closed]
    return {"total": a.debt.total(now), "unit": "points, not money", "by_kind": a.debt.by_kind(now),
            "history": [{"date": t, "points": a.debt.total(t)} for t in weeks],
            "if_ignored": [{"date": t, "points": a.debt.total(t)} for t in (now + timedelta(days=30 * n) for n in range(1, 7))],
            "identities": [{"identity": i, "points": points} for points, i in carried if points][:20],
            "solved": [{"identity": i.identity, "problem": i.kind, "detail": i.detail, "from": i.opened, "until": i.closed,
                        "evidence": i.evidence} for i in sorted(solved, key=lambda i: (i.closed, i.identity, i.key))],
            "combinations": [{"identity": c.identity, "problems": [i.detail for i in c.items], "worst_alone": c.worst_alone,
                              "together": c.together} for c in a.combinations],
            "fix_first": [
        {"identity": p.item.identity, "problem": p.item.kind, "detail": p.item.detail, "open_since": p.item.opened,
         "saves": p.saves, "evidence": p.item.evidence} for p in a.debt.payoffs(now)[:20]]}


@router.get("/evidence/{id}")
def evidence(id: str, a: Now) -> dict:
    """Any evidence id shown elsewhere can be opened here, so every claim can be checked at its source."""
    record = a.source_record(id)
    if record is None:
        raise HTTPException(404, f"no record called {id}")
    return record
