"""The enterprise register: records of an organisation, how they are connected, who is responsible, and what is still open."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import date, datetime
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..db.records import audit
from ..governance import store
from ..governance.access.store import visible
from ..governance.model import KINDS, RELATIONS, Link, Record, Refused, Register
from ..governance.questions import Question, open_questions
from ..governance.trace import Reached, trace
from .guard import Recorder, Viewer, member
from .people import Body

router = APIRouter(prefix="/governance", tags=["governance"], dependencies=[Depends(member)])
Value = str | bool | None


class OrganisationRow(BaseModel):
    id: str
    name: str
    about: str
    today: date
    fixed_day: bool  # a demo organisation lives on one fixed day


class FieldInfo(BaseModel):
    name: str
    label: str
    type: str
    options: list[str]
    required: bool
    decided: bool


class KindInfo(BaseModel):
    name: str
    label: str
    plural: str
    meaning: str
    prefixes: list[str]
    statuses: list[str]
    fields: list[FieldInfo]
    owners: list[str]


class RelationInfo(BaseModel):
    name: str
    source: str
    target: str
    says: str


class ModelInfo(BaseModel):
    kinds: list[KindInfo]
    relations: list[RelationInfo]


class QuestionRow(BaseModel):
    rule: str
    nature: Literal["missing", "overdue", "contradiction"]
    record: str
    kind: str
    name: str
    what: str
    why: str
    next: str
    involved: list[str]


class RecordRow(BaseModel):
    id: str
    kind: str
    name: str
    status: str  # as it counts today, so it can say 'expired'
    owners: dict[str, str | None]  # role: id of the person, empty if nobody is on record
    questions: int


class Summary(BaseModel):
    organisation: OrganisationRow
    counts: dict[str, int]  # by kind
    records: list[RecordRow]
    questions: list[QuestionRow]


class LinkRow(BaseModel):
    id: int
    relation: str
    sentence: str  # 'Payments Hub supports Customer payments'
    other: str
    other_name: str
    other_kind: str
    outgoing: bool
    basis: Literal["declared", "observed", "inferred"]
    since: date
    note: str


class OwnerRow(BaseModel):
    role: str
    owner: str
    name: str
    since: date
    until: date | None
    reason: str
    approved_by: str | None


class HistoryRow(BaseModel):
    at: datetime
    by: str
    action: str
    record: str
    other: str | None
    reason: str
    before: dict
    after: dict


class RecordView(BaseModel):
    id: str
    kind: str
    name: str
    status: str
    version: int
    values: dict[str, Value]
    roles: list[str]  # that have to be filled
    owners: list[OwnerRow]  # present and past
    links: list[LinkRow]
    questions: list[QuestionRow]
    history: list[HistoryRow]


class RouteStep(BaseModel):
    id: str
    name: str
    sentence: str  # the connection that led here
    basis: str


class Affected(BaseModel):
    id: str
    name: str
    kind: str
    certain: bool  # no step is a guess
    route: list[RouteStep]


class TraceView(BaseModel):
    start: str
    warning: str
    could_affect: list[Affected]
    rests_on: list[Affected]


Id = Annotated[str, Field(max_length=80)]
LinkId = Annotated[int, Field(ge=1, le=2**31 - 1)]
Reason = Annotated[str, Field(max_length=2000, description="why; it is kept in the history")]


class NewRecord(Body):
    kind: str
    id: Id
    name: str = Field(max_length=200)
    values: dict[str, Value] = Field(max_length=20)
    reason: Reason


class RecordChange(Body):
    version: int = Field(ge=1, le=2**31 - 1, description="the version you looked at; if it is out of date, nothing is changed")
    name: str | None = Field(None, max_length=200)
    values: dict[str, Value] = Field({}, max_length=20)
    reason: Reason


class NewLink(Body):
    source: Id
    relation: str
    target: Id
    basis: Literal["declared", "observed", "inferred"] = "declared"
    note: str = Field("", max_length=500)
    reason: Reason


class EndLink(Body):
    reason: Reason


class NewOwner(Body):
    role: str
    owner: Id
    since: date | None = Field(None, description="first day of the new owner; today if empty")
    reason: Reason


# --- helpers ---------------------------------------------------------------


def _load(request: Request, org: str) -> Register:
    with request.app.state.db.connect() as conn:
        try:
            return store.load(conn, org)
        except store.Unknown as e:
            raise HTTPException(404, str(e)) from None


def _found(r: Register, id: str) -> Record:
    if id not in r.records:
        raise HTTPException(404, f"no record called {id}")
    return r.records[id]


def _organisation(o) -> OrganisationRow:
    return OrganisationRow(id=o.id, name=o.name, about=o.about, today=o.today(), fixed_day=o.frozen_on is not None)


def _question(r: Register, q: Question) -> QuestionRow:
    x = r.records[q.record]
    return QuestionRow(**{**vars(q), "involved": list(q.involved)}, kind=x.kind, name=x.name)


def _sentence(r: Register, link: Link) -> str:
    return f"{r.records[link.source].name} {r.relation(link).says} {r.records[link.target].name}"


def _plain(value: object) -> Value:
    return value.isoformat() if isinstance(value, date) else value


def _view(request: Request, org: str, id: str) -> RecordView:
    # One transaction, so that the record and its history describe the same moment
    with request.app.state.db.connect() as conn:
        try:
            r, past = store.load(conn, org), store.history(conn, org, id)
        except store.Unknown as e:
            raise HTTPException(404, str(e)) from None
    x, links = _found(r, id), []
    for link in r.links:
        if id in (link.source, link.target):
            other = r.records[link.target if link.source == id else link.source]
            links.append(LinkRow(
                id=link.id, relation=link.relation, sentence=_sentence(r, link), other=other.id, other_name=other.name,
                other_kind=other.kind, outgoing=link.source == id, basis=link.basis, since=link.since, note=link.note))
    return RecordView(
        id=x.id, kind=x.kind, name=x.name, status=x.state(r.today), version=x.version,
        values={f.name: _plain(x[f.name]) for f in KINDS[x.kind].fields}, roles=list(r.roles(x)),
        owners=[OwnerRow(**{k: v for k, v in vars(o).items() if k != "record"}, name=r.records[o.owner].name)
                for o in reversed(r.owners) if o.record == id],
        links=links, questions=[_question(r, q) for q in open_questions(r) if q.record == id],
        history=[HistoryRow(**{k: h[k] for k in HistoryRow.model_fields}) for h in past])


def _affected(r: Register, found: Reached) -> Affected:
    x = r.records[found.id]
    route = [RouteStep(id=(at := s.link.source if s.against else s.link.target), name=r.records[at].name,
                       sentence=_sentence(r, s.link), basis=s.link.basis) for s in found.steps]
    return Affected(id=x.id, name=x.name, kind=x.kind, certain=found.certain, route=route)


def _change(
    request: Request, org: str, by: str, what: Callable[[sa.Connection], str | None], action: str, target: str
) -> str | None:
    """The change, its history and the audit entry are stored together, or not at all."""
    try:
        with request.app.state.db.begin() as conn:
            result = what(conn)
            audit(conn, by, action, target, organisation=org)
            return result
    except store.Unknown as e:
        raise HTTPException(404, str(e)) from None
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    except store.Conflict as e:
        raise HTTPException(409, str(e)) from None


# --- reading ---------------------------------------------------------------


@router.get("/organisations")
def organisations(request: Request, account: Viewer) -> list[OrganisationRow]:
    """The organisations this login may see."""
    with request.app.state.db.connect() as conn:
        mine = visible(conn, account.username)
        return [_organisation(o) for o in store.organisations(conn) if o.id in mine]


@router.get("/model")
def model(_: Viewer) -> ModelInfo:
    """The kinds of record, their fields, and how they may be connected."""
    kinds = [KindInfo(name=k.name, label=k.label, plural=k.plural, meaning=k.meaning, prefixes=list(k.prefixes),
                      statuses=list(k.statuses), owners=list(k.owners), fields=[FieldInfo(**vars(f)) for f in k.fields])
             for k in KINDS.values()]
    return ModelInfo(kinds=kinds, relations=[
        RelationInfo(name=x.name, source=x.source, target=x.target, says=x.says) for x in RELATIONS])


@router.get("/{org}/records")
def records(org: str, request: Request, _: Viewer) -> Summary:
    """Every record with its owners, and all open questions."""
    r = _load(request, org)
    found = open_questions(r)
    asked = Counter(q.record for q in found)
    rows = [RecordRow(id=x.id, kind=x.kind, name=x.name, status=x.state(r.today), questions=asked[x.id],
                      owners={role: r.owner(x.id, role) for role in r.roles(x)}) for x in r.records.values()]
    return Summary(organisation=_organisation(r.organisation), records=rows, questions=[_question(r, q) for q in found],
                   counts={k: len(r.of(k)) for k in KINDS})


@router.get("/{org}/records/{id}")
def record(org: str, id: str, request: Request, _: Viewer) -> RecordView:
    """One record: fields, owners over time, connections, open questions and every change."""
    return _view(request, org, id)


@router.get("/{org}/records/{id}/trace")
def traced(org: str, id: str, request: Request, _: Viewer) -> TraceView:
    """What trouble here could affect, and what this rests on, each with the shortest route."""
    r = _load(request, org)
    _found(r, id)
    return TraceView(
        start=id, warning="Follows recorded connections. It shows what could be affected, not that anything has happened.",
        could_affect=[_affected(r, x) for x in trace(r, id)], rests_on=[_affected(r, x) for x in trace(r, id, upstream=True)])


# --- changing --------------------------------------------------------------


@router.post("/{org}/records", status_code=201)
def add_record(org: str, body: NewRecord, request: Request, account: Recorder) -> RecordView:
    """Register something new. It always starts at the first status of its kind."""
    _change(request, org, account.username, lambda conn: store.create(
        conn, org, account.username, body.kind, body.id, body.name, body.values, body.reason), "governance.created", body.id)
    return _view(request, org, body.id)


@router.post("/{org}/records/{id}/changes")
def change_record(org: str, id: str, body: RecordChange, request: Request, account: Recorder) -> RecordView:
    """Change what a record says. Its status, and decisions such as an approval, cannot be changed this way."""
    _change(request, org, account.username, lambda conn: store.change(
        conn, org, account.username, id, body.version, body.values, body.reason, body.name), "governance.changed", id)
    return _view(request, org, id)


@router.post("/{org}/records/{id}/owner")
def change_owner(org: str, id: str, body: NewOwner, request: Request, account: Recorder) -> RecordView:
    """Name the person responsible from one day on. Earlier owners stay on record."""
    _change(request, org, account.username, lambda conn: store.give_ownership(
        conn, org, account.username, id, body.role, body.owner, body.reason, since=body.since), "governance.owner", id)
    return _view(request, org, id)


@router.post("/{org}/links", status_code=201)
def add_link(org: str, body: NewLink, request: Request, account: Recorder) -> RecordView:
    """Connect two records. Returns the first one."""
    _change(request, org, account.username, lambda conn: store.connect(
        conn, org, account.username, body.source, body.relation, body.target, body.reason, basis=body.basis,
        note=body.note), "governance.connected", f"{body.source} {body.relation} {body.target}")
    return _view(request, org, body.source)


@router.post("/{org}/links/{link}/end")
def end_link(org: str, link: LinkId, body: EndLink, request: Request, account: Recorder) -> RecordView:
    """End a connection today. It is not deleted. Returns the record it started from."""
    source = _change(request, org, account.username, lambda conn: store.disconnect(
        conn, org, account.username, link, body.reason), "governance.disconnected", str(link))
    return _view(request, org, source)
