"""Technology risk: ratings that explain themselves, treatments, acceptance for a limited time, and the method behind them."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..auth.accounts import Account
from ..governance import store
from ..governance.access import store as access
from ..governance.access.model import Book
from ..governance.controls.model import DESIGN, OPERATION
from ..governance.controls.rules import design, operation
from ..governance.model import ACCOUNTABLE, CATEGORIES, Refused, Register
from ..governance.questions import control_standing
from ..governance.risk import store as risks
from ..governance.risk.method import CONCLUSIONS
from ..governance.risk.model import Assessment, RiskBook, Treatment
from ..governance.risk.rules import (
    advice,
    closers,
    closing_obstacles,
    concerns,
    confirmers,
    escalated,
    finishers,
    may_conclude,
    reach,
    risk_questions,
    today,
    treatment_deciders,
)
from .access import Acting, Actor, Named
from .governance import HistoryRow, Id, LinkId, OrganisationRow, QuestionRow, Reason, _change, _organisation, _question
from .guard import Manager, Recorder, Viewer, member
from .people import Body

router = APIRouter(prefix="/governance/{org}/risks", tags=["technology risk"], dependencies=[Depends(member)])
Category = Literal[CATEGORIES]
Conclusion = Literal["effective", "partly", "failed", "not-shown"]
Kind = Literal["reduce", "avoid", "transfer", "accept"]


class RatingRow(BaseModel):
    inherent: str  # as if there were no controls
    residual: str  # with what the controls are shown to do
    why: list[str]  # the calculation in sentences


class RiskRow(Named):
    category: Category
    status: str  # as it counts today, so it can say 'acceptance-expired'
    owner: str | None
    inherent: str | None  # empty: nobody has rated it. That does not mean it is small
    residual: str | None
    appetite: str  # the highest rating the bank wants to live with
    above: bool | None  # the rating is higher than that
    outdated: bool
    accepted_until: date | None
    escalated: bool  # something is overdue for longer than the method allows
    questions: int


class ConcernRow(BaseModel):
    question: QuestionRow
    risks: list[Named]  # open risks that already speak of it


class MethodRow(BaseModel):
    version: int
    made_by: str
    made_on: date
    reason: str
    body: dict


class RiskSummary(BaseModel):
    organisation: OrganisationRow
    acting_as: str | None
    may_choose: bool
    actors: list[Actor]
    risks: list[RiskRow]
    questions: list[QuestionRow]
    concerns: list[ConcernRow]
    methods: list[MethodRow]  # the newest first
    targets: list[Named]  # what a new risk may be connected to


class JudgedRow(BaseModel):
    control: str
    name: str
    nature: str
    conclusion: Conclusion
    meaning: str
    reason: str


class AssessmentRow(RatingRow):
    id: int
    likelihood_after: int
    impact_after: int
    method: int
    scenario: str
    likelihood: int
    likelihood_name: str
    likelihood_reason: str
    impacts: dict[str, int]
    impact_names: dict[str, str]
    impact_reason: str
    controls: list[JudgedRow]
    person: str
    day: date
    confirmed: bool | None
    decided_by: str | None
    decision_reason: str | None
    decided_on: date | None


class ActionRow(BaseModel):
    id: int
    what: str
    owner: str
    due: date
    late: bool
    done_on: date | None
    done_by: str | None
    note: str | None
    evidence: str | None
    able: list[Named]


class TreatmentRow(BaseModel):
    id: int
    kind: Kind
    plan: str
    rating: str  # the rating it was decided for
    until: date | None
    proposed_by: str
    proposed_on: date
    agreed: bool | None
    decided_by: str | None
    decision_reason: str | None
    decided_on: date | None
    ended_on: date | None
    ended_because: str | None
    actions: list[ActionRow]


class ControlRow(Named):
    nature: str
    status: str
    standing: str  # what the evidence allows one to say today
    evidence: list[str]
    design: str  # what the tests allow one to say about each question
    operation: str
    possible: list[Conclusion]  # empty if it is not in operation


class ReachRow(Named):
    kind: str
    route: list[str]
    certain: bool


class AdviceRow(BaseModel):
    what: str
    would_give: str | None


class TodayRow(BaseModel):
    outdated: list[str]
    rating: RatingRow | None  # what the same judgements would give now; empty if the scales have changed


class RiskView(RiskRow):
    cause: str
    event: str
    impact: str
    source: str | None
    affects: list[Named]
    reach: list[ReachRow]
    controls: list[ControlRow]
    current: AssessmentRow | None
    now: TodayRow | None
    waiting: AssessmentRow | None
    confirmers: list[Named]
    treatment: TreatmentRow | None
    proposal: TreatmentRow | None
    deciders: list[Named]
    advice: list[AdviceRow]
    obstacles: list[str]  # why it cannot be closed
    closers: list[Named]
    evidence: list[Named]  # that can be named when an action is done
    past_assessments: list[AssessmentRow]
    past_treatments: list[TreatmentRow]
    open_questions: list[QuestionRow]
    history: list[HistoryRow]


Level = Annotated[int, Field(ge=1, le=7)]


class Judgements(Body):
    scenario: Reason
    likelihood: Level
    likelihood_reason: Reason
    impacts: dict[str, Level] = Field(max_length=8)
    impact_reason: Reason
    controls: dict[str, SaidOfControl] = Field(max_length=100)


class SaidOfControl(Body):
    conclusion: Conclusion
    reason: str = Field("", max_length=2000)


class NewAssessment(Judgements):
    acting: Id | None = None


class Preview(Body):
    likelihood: Level
    impacts: dict[str, Level] = Field(max_length=8)
    controls: dict[str, Conclusion] = Field(max_length=100)


class Decision(Acting):
    agree: bool


class NewAction(Body):
    what: str = Field(max_length=2000)
    owner: Id
    due: date


class NewTreatment(Body):
    acting: Id | None = None
    kind: Kind
    plan: Reason
    until: date | None = None
    actions: list[NewAction] = Field([], max_length=20)


class Done(Acting):
    evidence: Id | None = None


class NewRisk(Acting):
    id: Id
    name: str = Field(max_length=200)
    category: Category
    cause: str = Field(max_length=2000)
    event: str = Field(max_length=2000)
    impact: str = Field(max_length=2000)
    source: str | None = Field(None, max_length=2000)
    affects: list[Id] = Field(min_length=1, max_length=20)
    owner: Id


class NewMethod(Body):
    based_on: int = Field(ge=0, le=2**31 - 1, description="the newest version you have read")
    body: dict
    reason: Reason


Judgements.model_rebuild()
NewAssessment.model_rebuild()

# --- helpers ---------------------------------------------------------------


class Look:
    """One organisation at one moment, with names instead of ids where a person reads them."""

    def __init__(self, request: Request, org: str):
        with request.app.state.db.connect() as conn:
            self.r: Register = store.load(conn, org)
            self.book: RiskBook = risks.load_risks(conn, org)
            self.access: Book = access.load_book(conn, org)
        self.questions = risk_questions(self.r, self.book)

    def name(self, id: str | None) -> str | None:
        return self.r.records[id].name if id else None

    def named(self, ids) -> list[Named]:
        return [Named(id=i, name=self.name(i)) for i in ids]

    def row(self, x) -> RiskRow:
        r, book, a, method = self.r, self.book, self.book.current(x.id), self.book.method
        appetite = method.appetite(x["category"])
        closed = x.status == "closed"
        return RiskRow(
            id=x.id, name=x.name, category=x["category"], status=x.state(r.today), owner=self.name(r.owner(x.id, "risk")),
            inherent=a and a.inherent, residual=a and a.residual, appetite=appetite,
            above=method.worse(a.residual, appetite) if a else None,
            outdated=bool(a and not closed and today(r, book, a).outdated), accepted_until=x["accepted_until"],
            escalated=not closed and escalated(r, book, x.id), questions=sum(q.record == x.id for q in self.questions))

    def assessment(self, a: Assessment) -> AssessmentRow:
        m = self.book.methods[a.method]
        return AssessmentRow(**{
            **{k: v for k, v in vars(a).items() if k in AssessmentRow.model_fields}, "person": self.name(a.person),
            "why": list(a.why), "decided_by": self.name(a.decided_by),
            "likelihood_name": m["likelihood"][a.likelihood - 1]["name"],
            "impact_names": {k: m["impact"][v - 1]["name"] for k, v in a.impacts.items()},
            "controls": [JudgedRow(**vars(c), meaning=CONCLUSIONS[c.conclusion]) for c in a.controls]})

    def treatment(self, t: Treatment) -> TreatmentRow:
        applies = t.agreed and t.ended_on is None
        actions = [ActionRow(
            id=x.id, what=x.what, owner=self.name(x.owner), due=x.due, done_on=x.done_on, done_by=self.name(x.done_by),
            note=x.note, evidence=self.name(x.evidence), late=bool(applies and x.done_on is None and x.due < self.r.today),
            able=self.named(finishers(self.r, self.book.method, t.risk, x)) if applies and x.done_on is None else [])
            for x in t.actions]
        people = {"proposed_by": self.name(t.proposed_by), "decided_by": self.name(t.decided_by)}
        plain = {k: v for k, v in vars(t).items() if k in TreatmentRow.model_fields}
        return TreatmentRow(**{**plain, **people, "actions": actions})


def _act(request: Request, org: str, account: Account, chosen: str | None, what: Callable, action: str, target: str):
    """Finds out as whom this login acts, then makes the change."""
    return _change(request, org, account.username, lambda conn: what(
        conn, org, account.username, access.acting_person(conn, org, account.username, chosen)), action, target)


def _view(request: Request, org: str, id: str) -> RiskView:
    look = Look(request, org)
    r, book, x = look.r, look.book, look.r.records.get(id)
    if x is None or x.kind != "risk" or book.method is None:
        raise HTTPException(404, f"no risk called {id}")
    with request.app.state.db.connect() as conn:
        past = store.history(conn, org, id)
    a, waiting, now, proposal = book.current(id), book.waiting(id), book.treatment(id), book.proposal(id)
    controls = []
    for c in r.linked(id, "mitigates", back=True):
        standing, found = control_standing(r, c)
        working = c.status == "in-operation"
        controls.append(ControlRow(
            id=c.id, name=c.name, nature=c["nature"], status=c.status, standing=standing,
            evidence=[f"{e.name}: {e.state(r.today).replace('-', ' ')}" for e in found],
            design=DESIGN[design(r, c).code], operation=OPERATION[operation(r, c).code],
            possible=list(may_conclude(r, c)) if working else []))
    same = today(r, book, a) if a else None
    return RiskView(
        **vars(look.row(x)), cause=x["cause"], event=x["event"], impact=x["impact"], source=x["source"], controls=controls,
        affects=look.named(y.id for y in r.linked(id, "affects")),
        reach=[ReachRow(id=y.id, name=y.name, kind=y.kind, route=list(route), certain=ok) for y, route, ok in reach(r, id)],
        current=look.assessment(a) if a else None, waiting=look.assessment(waiting) if waiting else None,
        now=TodayRow(outdated=list(same.outdated), rating=same.rating and RatingRow(
            inherent=same.rating.inherent, residual=same.rating.residual, why=list(same.rating.why))) if same else None,
        confirmers=look.named(confirmers(r, book.method, waiting)) if waiting else [],
        treatment=look.treatment(now) if now else None, proposal=look.treatment(proposal) if proposal else None,
        deciders=look.named(treatment_deciders(r, book.method, proposal)) if proposal else [],
        advice=[AdviceRow(**vars(y)) for y in advice(r, book, look.access, id)] if x.status != "closed" else [],
        obstacles=closing_obstacles(r, book, id), closers=look.named(closers(r, book, id)),
        evidence=look.named(y.id for y in r.of("evidence")),
        past_assessments=[look.assessment(y) for y in reversed(book.assessments) if y.risk == id and y not in (a, waiting)],
        past_treatments=[look.treatment(y) for y in reversed(book.treatments) if y.risk == id and y not in (now, proposal)],
        open_questions=[_question(r, q) for q in look.questions if q.record == id],
        history=[HistoryRow(**{k: h[k] for k in HistoryRow.model_fields}) for h in past])


# --- reading ---------------------------------------------------------------


@router.get("")
def overview(org: str, request: Request, account: Viewer) -> RiskSummary:
    """Every risk with its two ratings and its limit, what does not fit, access findings, and every version of the method."""
    look = Look(request, org)
    r, book = look.r, look.book
    with request.app.state.db.connect() as conn:
        try:
            person, choose = access.acting_person(conn, org, account.username, None), False
        except Refused:
            person, choose = None, r.organisation.frozen_on is not None
    people = [x for x in r.of("identity") if x["type"] in ACCOUNTABLE and x.status == "active"]
    return RiskSummary(
        organisation=_organisation(r.organisation), acting_as=person, may_choose=choose,
        actors=[Actor(id=x.id, name=x.name, department=x["department"]) for x in people],
        risks=[look.row(x) for x in r.of("risk")] if book.method else [], questions=[_question(r, q) for q in look.questions],
        concerns=[ConcernRow(question=_question(r, c.question), risks=look.named(c.risks)) for c in concerns(r, look.access)],
        methods=[MethodRow(version=v, body=book.methods[v].body, **book.about[v]) for v in sorted(book.methods, reverse=True)],
        targets=look.named(x.id for k in ("application", "service", "identity", "third-party", "project") for x in r.of(k)))


@router.get("/{id}")
def risk(org: str, id: str, request: Request, _: Viewer) -> RiskView:
    """One risk: what it would touch, its controls, both ratings with every step of the calculation, treatment and history."""
    return _view(request, org, id)


@router.post("/{id}/preview")
def preview(org: str, id: str, body: Preview, request: Request, _: Viewer) -> RatingRow:
    """What these judgements would give with the present method. Stores nothing."""
    look = Look(request, org)
    x = look.r.records.get(id)
    if x is None or x.kind != "risk" or look.book.method is None:
        raise HTTPException(404, f"no risk called {id}")
    said = risks.Judgement("-", body.likelihood, "-", body.impacts, "-", {c: (x, "-") for c, x in body.controls.items()})
    try:
        _, found = risks.work_out(look.r, look.book.method, id, said)
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return RatingRow(inherent=found.inherent, residual=found.residual, why=list(found.why))


# --- changing --------------------------------------------------------------


@router.post("", status_code=201)
def identify(org: str, body: NewRisk, request: Request, account: Recorder) -> RiskView:
    """Register a risk together with what it would affect and who answers for it. It has no rating yet."""
    values = {k: getattr(body, k) for k in ("category", "cause", "event", "impact", "source")}
    _act(request, org, account, body.acting, lambda *at: risks.identify(
        *at, body.id, body.name, values, body.affects, body.owner, body.reason), "risk.identified", body.id)
    return _view(request, org, body.id)


@router.post("/{id}/assessments", status_code=201)
def assess(org: str, id: str, body: NewAssessment, request: Request, account: Recorder) -> RiskView:
    """Judge a risk. The rating is calculated, and counts as soon as somebody else has confirmed it."""
    said = risks.Judgement(body.scenario, body.likelihood, body.likelihood_reason, body.impacts, body.impact_reason,
                           {k: (v.conclusion, v.reason) for k, v in body.controls.items()})
    _act(request, org, account, body.acting, lambda *at: risks.assess(*at, id, said), "risk.assessed", id)
    return _view(request, org, id)


@router.post("/assessments/{id}/decision")
def confirm(org: str, id: LinkId, body: Decision, request: Request, account: Recorder) -> RiskView:
    """Confirm or reject the judgements of somebody else."""
    found = _act(request, org, account, body.acting, lambda *at: risks.confirm(*at, id, body.agree, body.reason),
                 "risk.rating.confirmed" if body.agree else "risk.rating.rejected", str(id))
    return _view(request, org, found)


@router.post("/{id}/treatments", status_code=201)
def propose(org: str, id: str, body: NewTreatment, request: Request, account: Recorder) -> RiskView:
    """Propose how to treat a risk. Accepting it has a last day; everything else has actions with an owner and a date."""
    _act(request, org, account, body.acting, lambda *at: risks.propose(
        *at, id, body.kind, body.plan, until=body.until, actions=[(a.what, a.owner, a.due) for a in body.actions]),
         "risk.treatment.proposed", id)
    return _view(request, org, id)


@router.post("/treatments/{id}/decision")
def decide(org: str, id: LinkId, body: Decision, request: Request, account: Recorder) -> RiskView:
    """Agree to a treatment or refuse it. Accepting a risk takes somebody who is entitled for its rating."""
    found = _act(request, org, account, body.acting, lambda *at: risks.decide(*at, id, body.agree, body.reason),
                 "risk.treatment.agreed" if body.agree else "risk.treatment.refused", str(id))
    return _view(request, org, found)


@router.post("/actions/{id}/done")
def finish(org: str, id: LinkId, body: Done, request: Request, account: Recorder) -> RiskView:
    """Say that an action is done. The rating stays until somebody assesses the risk again."""
    found = _act(request, org, account, body.acting, lambda *at: risks.finish(*at, id, body.reason, body.evidence),
                 "risk.action.done", str(id))
    return _view(request, org, found)


@router.post("/{id}/close")
def close(org: str, id: str, body: Acting, request: Request, account: Recorder) -> RiskView:
    """Close a risk that was shown to be within the limit. Refused for an accepted, outdated or unproven one."""
    _act(request, org, account, body.acting, lambda *at: risks.close(*at, id, body.reason), "risk.closed", id)
    return _view(request, org, id)


@router.post("/method/versions", status_code=201)
def set_method(org: str, body: NewMethod, request: Request, account: Manager) -> RiskSummary:
    """Write a new version of the method. Only administrators. Old ratings keep the version they were made with."""
    _change(request, org, account.username, lambda conn: risks.set_method(
        conn, org, account.username, body.based_on, body.body, body.reason), "risk.method", org)
    return overview(org, request, account)
