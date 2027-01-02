"""Access governance: who can do what, requests and their decisions, joining, moving and leaving, and access reviews."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from ..auth.accounts import Account
from ..governance import store
from ..governance.access import store as access
from ..governance.access.lifecycle import Plan, plan_change
from ..governance.access.model import STEPS, Access, AccessRequest, Book, Policy
from ..governance.access.rules import access_questions, conflicts, effective, may_review, open_steps, steps_needed
from ..governance.model import ACCOUNTABLE, Refused, Register
from .governance import Id, LinkId, OrganisationRow, QuestionRow, Reason, _change, _organisation, _question
from .guard import Recorder, Viewer, member
from .people import Body

router = APIRouter(prefix="/governance/{org}/access", tags=["access governance"], dependencies=[Depends(member)])
Basis = Literal["standing", "temporary", "emergency"]


class Named(BaseModel):
    id: str
    name: str


class Actor(Named):
    department: str | None


class IdentityRow(Named):
    type: str
    department: str | None
    status: str
    manager: str | None  # the line manager's name
    access: int
    privileged: int  # far-reaching permissions held today, also those passed on by others
    last_used: date | None
    questions: int


class StepRow(BaseModel):
    step: str
    meaning: str
    why: str
    able: list[Named]  # who can take it; empty if nobody can


class DecisionRow(BaseModel):
    step: str
    person: str
    approve: bool
    reason: str
    day: date


class RequestRow(BaseModel):
    id: int
    identity: str
    name: str
    what: str
    permissions: list[str]
    basis: Basis
    last_day: date | None
    requested_by: str
    reason: str
    status: str
    made_on: date
    decisions: list[DecisionRow]
    missing: list[StepRow]


class ReviewItemRow(BaseModel):
    id: int
    identity: str
    name: str
    what: str
    last_used: date | None
    ended: bool
    person: str | None
    keep: bool | None
    reason: str | None
    day: date | None
    able: list[Named]


class ReviewRow(BaseModel):
    id: int
    name: str
    scope: str
    due: date
    opened_on: date
    closed_on: date | None
    items: list[ReviewItemRow]


class PermissionRow(BaseModel):
    id: str
    application: str
    label: str
    privileged: bool


class RoleRow(Named):
    purpose: str
    department: str | None
    types: list[str]
    owner: str
    included: list[str]
    eligible: list[str]


class ConflictRow(BaseModel):
    name: str
    why: str
    first: list[str]
    second: list[str]


class AccessSummary(BaseModel):
    organisation: OrganisationRow
    acting_as: str | None  # the person this login is; empty if it may play anybody of a fictional organisation
    may_choose: bool
    actors: list[Actor]
    identities: list[IdentityRow]
    questions: list[QuestionRow]
    requests: list[RequestRow]
    reviews: list[ReviewRow]
    roles: list[RoleRow]
    permissions: list[PermissionRow]
    conflicts: list[ConflictRow]
    policy: dict[str, int | list[str]]


class AccessRow(BaseModel):
    id: int
    what: str
    role: str | None
    permissions: list[str]
    privileged: list[str]
    basis: Basis
    since: date
    last_day: date | None
    active: bool
    reason: str
    approved_by: str | None
    last_used: date | None
    confirmed_on: date | None
    review_due: date


class EffectiveRow(BaseModel):
    permission: str
    application: str
    privileged: bool
    through: list[str]  # names, from the original holder to this identity


class PassedRow(BaseModel):
    id: int
    permission: str
    giver: str
    receiver: str
    since: date
    reason: str
    works: bool  # the giver still holds it


class HeldConflict(BaseModel):
    name: str
    why: str
    first: list[str]
    second: list[str]


class AccessView(BaseModel):
    id: str
    name: str
    type: str
    department: str | None
    purpose: str
    status: str
    manager: str | None
    owner: str | None  # of an account, machine or agent
    last_used: date | None
    access: list[AccessRow]  # present first, then what has ended
    can: list[EffectiveRow]
    conflicts: list[HeldConflict]
    passed: list[PassedRow]
    requests: list[RequestRow]
    reviews: list[ReviewItemRow]
    questions: list[QuestionRow]
    related: list[Named]  # risks, issues, exceptions, controls and evidence on record for it or its applications


class PlanItem(BaseModel):
    action: Literal["remove", "keep", "request"]
    what: str
    why: str
    permissions: list[str]
    privileged: list[str]
    applications: list[str]
    owners: list[str]
    approval: str
    confirmation: str


class PlanView(BaseModel):
    identity: str
    kind: Literal["joiner", "mover", "leaver"]
    department: str | None
    role: str | None
    items: list[PlanItem]
    possible: list[str]
    conflicts_if_nothing_removed: list[str]
    conflicts_afterwards: list[str]
    passed_on: list[str]
    responsibilities: list[str]
    reports: list[str]
    implications: list[str]
    allowed: list[Named]
    seal: str = Field(description="send it back to carry out exactly this plan")


class Acting(Body):
    acting: Id | None = Field(None, description="as whom you act. Only in a fictional organisation may you choose")
    reason: Reason


class NewRequest(Acting):
    identity: Id
    role: Id | None = None
    permission: Annotated[str, Field(max_length=160)] | None = None
    basis: Basis = "standing"
    last_day: date | None = None


class NewDecision(Acting):
    approve: bool


class Move(Acting):
    seal: str = Field(max_length=64)
    role: Id | None = None
    leaving: bool = False


class Joiner(Acting):
    id: Id
    name: str = Field(max_length=200)
    type: Literal["employee", "contractor", "third-party"] = "employee"
    purpose: str = Field(max_length=2000)
    manager: Id
    role: Id


class NewReview(Body):
    acting: Id | None = None
    name: str = Field(max_length=200)
    scope: Literal["privileged", "all"]
    due: date


class Judgement(Acting):
    keep: bool


class CloseReview(Body):
    acting: Id | None = None


# --- helpers ---------------------------------------------------------------


class Look:
    """One organisation at one moment, with names instead of ids where a person reads them."""

    def __init__(self, request: Request, org: str):
        with request.app.state.db.connect() as conn:
            self.r: Register = store.load(conn, org)
            self.book: Book = access.load_book(conn, org)
        self.can = effective(self.r, self.book)
        self.questions = access_questions(self.r, self.book)

    def name(self, id: str | None) -> str | None:
        return self.r.records[id].name if id else None

    def named(self, ids) -> list[Named]:
        return [Named(id=i, name=self.name(i)) for i in ids]

    def labels(self, permissions) -> list[str]:
        return [self.book.permissions[p].label for p in sorted(permissions)]

    def last_used(self, identity: str) -> date | None:
        return max((a.last_used for a in self.book.access if a.identity == identity and a.last_used), default=None)

    def manager(self, identity: str) -> str | None:
        return next((m.name for m in self.r.linked(identity, "reports-to")), None)

    def request(self, q: AccessRequest) -> RequestRow:
        missing = []
        if q.status == "open":
            why = steps_needed(self.r, self.book, q)
            missing = [StepRow(step=s, meaning=STEPS[s], why=why[s], able=self.named(able))
                       for s, able in open_steps(self.r, self.book, q).items()]
        return RequestRow(
            id=q.id, identity=q.identity, name=self.name(q.identity), what=self.book.label(q), basis=q.basis,
            permissions=self.labels(self.book.gives(q)), last_day=_last_day(q), requested_by=self.name(q.requested_by),
            reason=q.reason, status=q.status, made_on=q.made_on, missing=missing,
            decisions=[DecisionRow(**{**vars(d), "person": self.name(d.person)}) for d in q.decisions])

    def item(self, i) -> ReviewItemRow:
        a = next(a for a in self.book.access if a.id == i.access)
        people = [x.id for x in self.r.of("identity") if x["type"] in ACCOUNTABLE and x.status == "active"]
        able = [p for p in people if may_review(self.r, self.book, a, p)] if i.keep is None else []
        return ReviewItemRow(id=i.id, identity=i.identity, name=self.name(i.identity), what=self.book.label(a), keep=i.keep,
                             last_used=a.last_used, ended=not a.on(self.r.today), person=self.name(i.person), reason=i.reason,
                             day=i.day, able=self.named(able))

    def access(self, a: Access) -> AccessRow:
        last = self.book.confirmed(a)
        return AccessRow(
            id=a.id, what=self.book.label(a), role=a.role, permissions=self.labels(self.book.gives(a)), basis=a.basis,
            privileged=self.labels(self.book.privileged(self.book.gives(a))), since=a.since, last_day=_last_day(a),
            active=a.on(self.r.today), reason=a.reason, approved_by=self.name(a.approved_by), last_used=a.last_used,
            confirmed_on=last.day if last else None, review_due=self.book.review_due(a))

    def found_conflicts(self, permissions) -> list[HeldConflict]:
        return [HeldConflict(name=c.name, why=c.why, first=self.labels(a), second=self.labels(b))
                for c, a, b in conflicts(self.book, permissions)]


def _last_day(x: Access | AccessRequest) -> date | None:
    """People think of the last day on which something works, the records keep the first day on which it does not."""
    last = x.until - timedelta(days=1) if x.until else None
    return max(last, x.since) if last and isinstance(x, Access) else last


def _policy(p: Policy) -> dict:
    return {k: list(v) if isinstance(v, tuple) else v for k, v in vars(p).items()}


def _act(request: Request, org: str, account: Account, chosen: str | None, what: Callable, action: str, target: str):
    """Finds out as whom this login acts, then makes the change."""
    return _change(request, org, account.username, lambda conn: what(
        conn, org, account.username, access.acting_person(conn, org, account.username, chosen)), action, target)


def _plan(look: Look, plan: Plan) -> PlanView:
    shown = {k: v for k, v in vars(plan).items() if k not in ("items", "allowed")}
    items = [PlanItem(**{k: getattr(i, k) for k in PlanItem.model_fields}) for i in plan.items]
    return PlanView(**shown, items=items, allowed=look.named(plan.allowed), seal=plan.seal)


def _view(request: Request, org: str, id: str) -> AccessView:
    look = Look(request, org)
    r, book, x = look.r, look.book, look.r.records.get(id)
    if x is None or x.kind != "identity":
        raise HTTPException(404, f"no identity called {id}")
    mine = sorted((a for a in book.access if a.identity == id), key=lambda a: (not a.on(r.today), a.id))
    can = look.can.get(id, {})
    around = {id, *(a.id for a in r.linked(id, "uses"))}
    related = {link.source for link in r.links if link.target in around and link.relation in ("affects", "concerns", "covers",
                                                                                             "applies-to")}
    related |= {link.source for link in r.links if link.relation == "shows" and link.target in related}
    return AccessView(
        id=id, name=x.name, type=x["type"], department=x["department"], purpose=x["purpose"], status=x.status,
        manager=look.manager(id), owner=look.name(r.owner(id, "accountable")), last_used=look.last_used(id),
        access=[look.access(a) for a in mine],
        can=[EffectiveRow(permission=book.permissions[p].label, application=look.name(book.permissions[p].app),
                          privileged=book.permissions[p].privileged, through=[look.name(i) for i in held.chain])
             for p, held in sorted(can.items())],
        conflicts=look.found_conflicts(can),
        passed=[PassedRow(id=d.id, permission=book.permissions[d.permission].label, giver=look.name(d.giver), since=d.since,
                          receiver=look.name(d.receiver), reason=d.reason,
                          works=d.on(r.today) and d.permission in look.can.get(d.giver, {}))
                for d in book.passed if id in (d.giver, d.receiver)],
        requests=[look.request(q) for q in reversed(book.requests) if q.identity == id],
        reviews=[look.item(i) for v in reversed(book.reviews) for i in v.items if i.identity == id],
        questions=[_question(r, q) for q in look.questions if q.record == id],
        related=look.named(sorted(related)))


# --- reading ---------------------------------------------------------------


@router.get("")
def overview(org: str, request: Request, account: Viewer) -> AccessSummary:
    """Everybody's access at a glance, what does not fit, what waits for a decision, and the rules behind it."""
    look = Look(request, org)
    r, book = look.r, look.book
    with request.app.state.db.connect() as conn:
        try:
            person, choose = access.acting_person(conn, org, account.username, None), False
        except Refused:
            person, choose = None, r.organisation.frozen_on is not None
    rows = [IdentityRow(
        id=x.id, name=x.name, type=x["type"], department=x["department"], status=x.status, manager=look.manager(x.id),
        access=len(book.held(x.id, r.today)), privileged=len(book.privileged(look.can.get(x.id, {}))),
        last_used=look.last_used(x.id), questions=sum(q.record == x.id for q in look.questions)) for x in r.of("identity")]
    return AccessSummary(
        organisation=_organisation(r.organisation), acting_as=person, may_choose=choose, identities=rows,
        policy=_policy(book.policy),
        actors=[Actor(id=x.id, name=x.name, department=x["department"]) for x in r.of("identity")
                if x["type"] in ACCOUNTABLE and x.status == "active"],
        questions=[_question(r, q) for q in look.questions], requests=[look.request(q) for q in reversed(book.requests)],
        reviews=[ReviewRow(**{**vars(v), "items": [look.item(i) for i in v.items]}) for v in reversed(book.reviews)],
        roles=[RoleRow(id=x.id, name=x.name, purpose=x.purpose, department=x.department, types=list(x.types),
                       owner=look.name(x.owner), included=look.labels(x.included), eligible=look.labels(x.eligible))
               for x in book.roles.values()],
        permissions=[PermissionRow(id=p.id, application=look.name(p.app), label=p.label, privileged=p.privileged)
                     for p in book.permissions.values()],
        conflicts=[ConflictRow(name=c.name, why=c.why, **{
            side: look.labels(p.id for p in book.permissions.values() if p.duty == duty)
            for side, duty in (("first", c.first), ("second", c.second))}) for c in book.conflicts])


@router.get("/identities/{id}")
def identity(org: str, id: str, request: Request, _: Viewer) -> AccessView:
    """One identity: profile, access with approvals and reviews, what it can really do and through whom."""
    return _view(request, org, id)


@router.get("/identities/{id}/plan")
def plan(org: str, id: str, request: Request, _: Viewer, role: Annotated[str | None, Query(max_length=80)] = None,
         leaving: bool = False) -> PlanView:
    """What a new job or leaving would mean: what to remove, keep and request, and why. Changes nothing."""
    look = Look(request, org)
    if id not in look.r.records:
        raise HTTPException(404, f"no identity called {id}")
    try:
        return _plan(look, plan_change(look.r, look.book, id, role=role, leaving=leaving))
    except Refused as e:
        raise HTTPException(422, str(e)) from None


# --- changing --------------------------------------------------------------


@router.post("/identities/{id}/changes")
def carry_out(org: str, id: str, body: Move, request: Request, account: Recorder) -> AccessView:
    """Carry out a plan for a move or for leaving: ends access at once, and asks for what is new. Grants nothing."""
    _act(request, org, account, body.acting, lambda *at: access.carry_out(
        *at, id, body.seal, body.reason, role=body.role, leaving=body.leaving),
         "access.left" if body.leaving else "access.moved", id)
    return _view(request, org, id)


@router.post("/joiners", status_code=201)
def join(org: str, body: Joiner, request: Request, account: Recorder) -> AccessView:
    """Register a new person and ask for the access of their job. They can do nothing until it is approved."""

    def act(conn, org, by, person):
        role = access.load_book(conn, org).roles.get(body.role)
        values = {"type": body.type, "department": role.department if role else None, "purpose": body.purpose,
                  "privileged": False}
        access.join(conn, org, by, person, body.id, body.name, values, body.manager, body.role, body.reason)

    _act(request, org, account, body.acting, act, "access.joined", body.id)
    return _view(request, org, body.id)


@router.post("/requests", status_code=201)
def ask(org: str, body: NewRequest, request: Request, account: Recorder) -> AccessView:
    """Ask for access. Only emergency access starts at once, and somebody else has to judge it afterwards."""
    until = body.last_day + timedelta(days=1) if body.last_day and body.last_day < date.max else None
    _act(request, org, account, body.acting, lambda *at: access.ask(
        *at, body.identity, body.reason, role=body.role, permission=body.permission, basis=body.basis, until=until),
        "access.requested", body.identity)
    return _view(request, org, body.identity)


def _request(request: Request, org: str, id: int) -> RequestRow:
    look = Look(request, org)
    return look.request(next(q for q in look.book.requests if q.id == id))


@router.post("/requests/{id}/decisions", status_code=201)
def decide(org: str, id: LinkId, body: NewDecision, request: Request, account: Recorder) -> RequestRow:
    """Approve or refuse one step of a request. Never your own request, nor access for yourself."""
    _act(request, org, account, body.acting, lambda *at: access.decide(*at, id, body.approve, body.reason),
         "access.approved" if body.approve else "access.refused", str(id))
    return _request(request, org, id)


@router.post("/requests/{id}/withdrawal")
def withdraw(org: str, id: LinkId, body: Acting, request: Request, account: Recorder) -> RequestRow:
    """Take back your own request."""
    _act(request, org, account, body.acting, lambda *at: access.withdraw(*at, id, body.reason), "access.withdrawn", str(id))
    return _request(request, org, id)


@router.post("/rights/{id}/end")
def end(org: str, id: LinkId, body: Acting, request: Request, account: Recorder) -> AccessView:
    """End one access today. It stays on record."""
    who = _act(request, org, account, body.acting, lambda *at: access.end_access(*at, id, body.reason), "access.ended", str(id))
    return _view(request, org, who)


@router.post("/passed/{id}/end")
def take_back(org: str, id: LinkId, body: Acting, request: Request, account: Recorder) -> AccessView:
    """Take back a permission that was passed on. Whoever gave it keeps it. Returns the identity that loses it."""
    who = _act(request, org, account, body.acting, lambda *at: access.take_back(*at, id, body.reason),
               "access.taken_back", str(id))
    return _view(request, org, who)


def _review(request: Request, org: str, id: int) -> ReviewRow:
    look = Look(request, org)
    v = next(v for v in look.book.reviews if v.id == id)
    return ReviewRow(**{**vars(v), "items": [look.item(i) for i in v.items]})


@router.post("/reviews", status_code=201)
def open_review(org: str, body: NewReview, request: Request, account: Recorder) -> ReviewRow:
    """Start a review: every privileged access, or all access, has to be confirmed or removed by a day."""
    id = _act(request, org, account, body.acting, lambda *at: access.open_review(*at, body.name, body.scope, body.due),
              "access.review.opened", body.name)
    return _review(request, org, id)


@router.post("/reviews/entries/{id}/decision")
def judge(org: str, id: LinkId, body: Judgement, request: Request, account: Recorder) -> AccessSummary:
    """Keep or remove one access in a review. Removing ends it at once."""
    _act(request, org, account, body.acting, lambda *at: access.judge(*at, id, body.keep, body.reason),
         "access.confirmed" if body.keep else "access.removed", str(id))
    return overview(org, request, account)


@router.post("/reviews/{id}/close")
def close(org: str, id: LinkId, body: CloseReview, request: Request, account: Recorder) -> ReviewRow:
    """Close a review. Refused while a decision is missing."""
    _act(request, org, account, body.acting, lambda *at: access.close_review(*at, id), "access.review.closed", str(id))
    return _review(request, org, id)

