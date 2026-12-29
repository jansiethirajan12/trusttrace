"""The stored states of the company, and what changed between two of them."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..db.companies import NoSnapshot, check_snapshots, list_snapshots
from ..db.records import audit
from ..engine.snapshots import Power, PowerChange, compare_states
from ..seeding import SeedError, store_company
from .analysis import Analysis
from .company import GraphEdge, Overview, _edge, overview
from .guard import Manager, Viewer
from .people import Body

router = APIRouter(prefix="/snapshots", tags=["snapshots"])


class Snapshot(BaseModel):
    label: str
    as_of: datetime
    stored_at: datetime
    current: bool


class NodeChange(BaseModel):
    id: str
    field: str
    before: str | None
    after: str | None


class EdgeChange(BaseModel):
    source: str
    target: str
    kind: str
    before: str
    after: str


class PowerItem(BaseModel):
    permission: str
    approved: bool
    weight: float


class IdentityChange(BaseModel):
    identity: str
    gained: list[PowerItem]
    lost: list[PowerItem]
    no_longer_approved: list[PowerItem]
    now_approved: list[PowerItem]
    drift_before: float
    drift_after: float
    debt_before: float
    debt_after: float


class SnapshotComparison(BaseModel):
    before: Overview
    after: Overview
    new_nodes: list[str]
    gone_nodes: list[str]
    changed_nodes: list[NodeChange]
    new_edges: list[GraphEdge]
    gone_edges: list[GraphEdge]
    changed_edges: list[EdgeChange]
    identities: list[IdentityChange]


@router.get("")
def snapshots(request: Request, _: Viewer) -> list[Snapshot]:
    """Latest state first. The current one is what every other screen shows."""
    with request.app.state.db.connect() as conn:
        rows = list_snapshots(conn)
    return [Snapshot(label=r.label, as_of=r.as_of, stored_at=r.created_at, current=i == 0) for i, r in enumerate(rows)]


class NewCompany(Body):
    seed: int = Field(ge=0, le=1_000_000, description="the same number always gives the same company")
    as_of: date | None = Field(None, description="store only what was on record at the end of that day")
    label: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,79}$")] | None = None


@router.post("", status_code=201)
def generate_company(body: NewCompany, request: Request, account: Manager) -> Snapshot:
    """Generate a fictional company and store it. If it is the latest state, every screen shows it from then on."""
    db = request.app.state.db
    try:
        label, _ = store_company(db, body.seed, body.label, body.as_of)
    except SeedError as e:
        raise HTTPException(422, str(e).replace("--as-of", "as_of")) from None
    except sa.exc.IntegrityError:
        raise HTTPException(409, "a snapshot with this label is already stored") from None
    with db.begin() as conn:
        audit(conn, account.username, "company.generated", label, seed=body.seed)
    return next(s for s in snapshots(request, account) if s.label == label)


class RecordCheck(BaseModel):
    label: str
    intact: bool | None  # empty: stored before hashes were kept, so it cannot be checked
    message: str


@router.get("/verify")
def verify(request: Request, _: Viewer) -> list[RecordCheck]:
    """Reads every stored source record again and compares each company with the hash made when it was stored."""
    with request.app.state.db.connect() as conn:
        return [RecordCheck(**vars(c)) for c in check_snapshots(conn)]


@router.get("/compare")
def compare(request: Request, _: Viewer, before: str, after: str) -> SnapshotComparison:
    """What appeared, disappeared or changed, who gained power, and how drift and debt moved."""
    store = request.app.state.analyses
    try:
        old, new = store.named(before), store.named(after)
    except NoSnapshot as e:
        raise HTTPException(404, str(e)) from None
    if old.world.now >= new.world.now:
        raise HTTPException(422, "the first snapshot must describe an earlier moment than the second")
    c = compare_states(old.found, new.found, new.cfg)

    def items(power: tuple[Power, ...]) -> list[PowerItem]:
        return [PowerItem(permission=str(p.perm), approved=p.approved, weight=p.weight) for p in power]

    def text(value: object) -> str | None:
        return None if value is None else ("yes" if value else "no") if isinstance(value, bool) else str(value)

    power = {p.identity: p for p in c.power}
    people = [id for a in (old, new) for id, n in a.world.nodes.items() if n.is_identity]
    rows = []
    for id in dict.fromkeys([*power, *people]):
        p = power.get(id, PowerChange(id, (), ()))
        row = IdentityChange(identity=id, gained=items(p.gained), lost=items(p.lost),
                             no_longer_approved=items(p.no_longer_approved), now_approved=items(p.now_approved),
                             drift_before=_drift(old, id), drift_after=_drift(new, id),
                             debt_before=_debt(old, id), debt_after=_debt(new, id))
        if id in power or row.drift_before != row.drift_after or row.debt_before != row.debt_after:
            rows.append(row)
    rows.sort(key=lambda r: (-(power[r.identity].unapproved_gain if r.identity in power else 0),
                             r.drift_before - r.drift_after, r.identity))
    return SnapshotComparison(
        before=overview(old), after=overview(new), new_nodes=list(c.new_nodes), gone_nodes=list(c.gone_nodes),
        changed_nodes=[NodeChange(id=n.id, field=n.field, before=text(n.before), after=text(n.after))
                       for n in c.changed_nodes],
        new_edges=[_edge(e) for e in c.new_edges], gone_edges=[_edge(e) for e in c.gone_edges],
        changed_edges=[EdgeChange(source=b.source, target=b.target, kind=b.kind, before=a.detail, after=b.detail)
                       for a, b in c.changed_edges],
        identities=rows)


def _drift(a: Analysis, id: str) -> float:
    return a.stories[id].now.score if id in a.stories else 0.0


def _debt(a: Analysis, id: str) -> float:
    return a.debt.of(id, a.world.now) if id in a.world.nodes else 0.0
