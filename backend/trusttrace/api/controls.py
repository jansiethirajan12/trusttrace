"""Control assurance: design and operation tested apart, reviewed evidence, and deficiencies until they are gone."""

from __future__ import annotations

import base64
import binascii
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from ..governance import store
from ..governance.access import store as access
from ..governance.controls import rules
from ..governance.controls import store as controls
from ..governance.controls.files import LARGEST, STARTS
from ..governance.controls.model import DESIGN, DESIGN_QUESTIONS, OPERATION, SAMPLE, TOLERATED, WAYS, Conclusion, ControlTest
from ..governance.model import ACCOUNTABLE, CATEGORIES, KINDS, Record, Refused, Register
from .access import Acting, Actor, Named
from .governance import HistoryRow, Id, LinkId, OrganisationRow, QuestionRow, Reason, _organisation, _question
from .guard import Recorder, Viewer, member
from .people import Body
from .risks import Decision, _act

router = APIRouter(prefix="/governance/{org}/controls", tags=["control assurance"], dependencies=[Depends(member)])
Aspect = Literal["design", "operation"]
Way = Literal[tuple(WAYS)]
Count = Annotated[int, Field(ge=0, le=10_000_000)]


class ConclusionRow(BaseModel):
    code: str
    says: str  # the code in words
    good: bool
    why: list[str]
    next: str | None
    test: int | None  # the test it rests on


class ControlRow(Named):
    owner: str | None
    status: str
    nature: str
    frequency: str
    design: ConclusionRow
    operation: ConclusionRow
    counts: bool  # a risk may be lowered by it today
    questions: int


class Standard(BaseModel):
    """The example rules of the fictional bank for testing."""

    questions: dict[str, str]  # about the design
    ways: dict[str, str]
    sample: dict[str, int]  # how many cases at least, by frequency
    tolerated: float
    largest_file: int
    file_types: list[str]


class ControlSummary(BaseModel):
    organisation: OrganisationRow
    acting_as: str | None
    may_choose: bool
    actors: list[Actor]
    controls: list[ControlRow]
    questions: list[QuestionRow]
    standard: Standard
    risks: list[Named]  # open risks that a new control may reduce
    applications: list[Named]


class AnswerRow(BaseModel):
    question: str
    answer: Literal["yes", "no", "unknown"]
    reason: str


class TestRow(BaseModel):
    id: int
    aspect: Aspect
    way: Way
    procedure: str
    finding: str
    answers: list[AnswerRow]
    period_start: date | None
    period_end: date | None
    population: int | None
    sample: int
    passed: int | None
    failed: int | None
    unknown: int | None
    needed: int | None
    evidence: list[Named]
    person: str
    day: date
    says: ConclusionRow  # what this test alone would say today
    confirmed: bool | None
    decided_by: str | None
    decision_reason: str | None
    decided_on: date | None
    deficient: bool
    issue: str | None
    able: list[Named]  # who may confirm it, while it waits


class SubmissionRow(BaseModel):
    id: int
    content: str
    reference: str | None
    file_name: str | None
    file_size: int | None
    sha256: str | None
    person: str
    day: date
    outcome: str | None
    decided_by: str | None
    remark: str | None
    decided_on: date | None


class EvidenceRow(Named):
    status: str  # as it counts today, so it can say 'expired'
    description: str
    owner: str | None
    period_start: date | None
    period_end: date | None
    valid_until: date | None
    due: date | None
    late: bool
    remark: str | None
    submissions: list[SubmissionRow]  # the newest first
    may_submit: list[Named]
    may_review: list[Named]


class IssueRow(Named):
    status: str
    severity: str
    owner: str | None
    description: str
    due: date | None
    late: bool
    aspect: Aspect  # what has to be tested again
    repaired: str | None
    repaired_by: str | None
    repaired_on: date | None
    may_repair: list[Named]
    obstacles: list[str]  # why it cannot be closed
    closers: list[Named]


class ControlView(ControlRow):
    objective: str
    evidence_needed: str
    category: str | None
    scope: str | None
    testing: str | None
    risks: list[Named]
    applications: list[Named]
    possible: list[str]  # what an assessment of a risk may say about it
    tests: list[TestRow]  # the newest first
    evidence: list[EvidenceRow]
    issues: list[IssueRow]
    testers: list[Named]
    switchers: list[Named]  # who may put it into operation or retire it
    open_questions: list[QuestionRow]
    history: list[HistoryRow]


class Answer(Body):
    answer: Literal["yes", "no", "unknown"]
    reason: Reason


class DesignTest(Body):
    aspect: Literal["design"]
    way: Way
    procedure: Reason
    finding: Reason
    answers: dict[str, Answer] = Field(max_length=10)
    acting: Id | None = None


class OperationTest(Body):
    aspect: Literal["operation"]
    way: Way
    procedure: Reason
    finding: Reason
    period_start: date
    period_end: date
    population: Count
    passed: Count
    failed: Count
    unknown: Count
    evidence: list[Id] = Field([], max_length=20)
    acting: Id | None = None


NewTest = Annotated[DesignTest | OperationTest, Field(discriminator="aspect")]


class NewControl(Acting):
    id: Id
    name: str = Field(max_length=200)
    objective: str = Field(max_length=2000)
    nature: Literal["preventive", "detective", "corrective"]
    frequency: Literal[tuple(SAMPLE)]
    evidence_needed: str = Field(max_length=2000)
    category: Literal[CATEGORIES] | None = None
    scope: str | None = Field(None, max_length=2000)
    testing: str | None = Field(None, max_length=2000)
    risks: list[Id] = Field(min_length=1, max_length=20)
    applications: list[Id] = Field([], max_length=20)
    owner: Id


class NewEvidence(Acting):
    id: Id
    name: str = Field(max_length=200)
    description: str = Field(max_length=2000)
    period_start: date
    period_end: date
    due: date
    owner: Id


class NewSubmission(Body):
    acting: Id | None = None
    content: Reason
    reference: str | None = Field(None, max_length=2000)
    file_name: str | None = Field(None, max_length=120)
    file: str | None = Field(None, max_length=LARGEST * 4 // 3 + 4, description="the content in base64")


class Review(Acting):
    outcome: Literal["accepted", "incomplete", "rejected"]
    valid_until: date | None = None


class NewIssue(Acting):
    name: str = Field(max_length=200)
    description: str = Field(max_length=2000)
    severity: Literal["low", "medium", "high", "critical"]
    owner: Id
    due: date


# --- helpers ---------------------------------------------------------------


class Look:
    """One organisation at one moment, with names instead of ids where a person reads them."""

    def __init__(self, request: Request, org: str):
        with request.app.state.db.connect() as conn:
            self.r: Register = store.load(conn, org)
            self.book = controls.load_controls(conn, org)
        self.questions = rules.control_questions(self.r, self.book)

    def name(self, id: str | None) -> str | None:
        return self.r.records[id].name if id else None

    def named(self, ids) -> list[Named]:
        return [Named(id=i, name=self.name(i)) for i in ids]

    def control(self, id: str) -> Record:
        x = self.r.records.get(id)
        if x is None or x.kind != "control":
            raise HTTPException(404, f"no control called {id}")
        return x

    def row(self, x: Record) -> ControlRow:
        return ControlRow(
            id=x.id, name=x.name, owner=self.name(self.r.owner(x.id, "control")), status=x.status, nature=x["nature"],
            frequency=x["frequency"], design=_said(rules.design(self.r, x), DESIGN),
            operation=_said(rules.operation(self.r, x), OPERATION), questions=sum(q.record == x.id for q in self.questions),
            counts=x.status == "in-operation" and bool({"effective", "partly"} & set(rules.possible(self.r, x))))

    def test(self, x: Record, t: ControlTest) -> TestRow:
        plain = {k: getattr(t, k) for k in TestRow.model_fields if hasattr(t, k)}
        return TestRow(**{
            **plain, "evidence": self.named(t.evidence), "person": self.name(t.person), "decided_by": self.name(t.decided_by),
            "answers": [AnswerRow(question=DESIGN_QUESTIONS[k], **t.answers[k]) for k in DESIGN_QUESTIONS if k in t.answers],
            "says": _said(controls.conclude(self.r, x, t), DESIGN if t.aspect == "design" else OPERATION),
            "deficient": rules.deficient(self.r, t),
            "able": self.named(rules.deciders_of(self.r, t)) if t.confirmed is None else []})

    def evidence(self, x: Record) -> EvidenceRow:
        r, state, last = self.r, x.state(self.r.today), self.book.latest(x.id)
        open_ = x.status in ("requested", "incomplete", "rejected")
        rows = [SubmissionRow(**{**{k: getattr(s, k) for k in SubmissionRow.model_fields}, "person": self.name(s.person),
                                 "decided_by": self.name(s.decided_by)})
                for s in reversed(self.book.submissions) if s.evidence == x.id]
        return EvidenceRow(
            id=x.id, name=x.name, status=state, owner=self.name(r.owner(x.id, "evidence")),
            submissions=rows,
            late=bool(open_ and x["due"] and x["due"] < r.today),
            may_submit=self.named(rules.submitters(r, x.id) if open_ else []),
            may_review=self.named(
                rules.reviewers(r, x.id, last and last.person) if state in ("submitted", "under-review") else []),
            **{k: x[k] for k in ("description", "period_start", "period_end", "valid_until", "due", "remark")})

    def issue(self, x: Record) -> IssueRow:
        r, fix, owner = self.r, self.book.fix(x.id), self.r.owner(x.id, "issue")
        return IssueRow(
            id=x.id, name=x.name, status=x.status, severity=x["severity"], owner=self.name(owner),
            description=x["description"], due=x["due"], late=bool(x.status != "closed" and x["due"] and x["due"] < r.today),
            aspect=rules.aspect_of(r, x.id),
            repaired=fix and fix.what, repaired_by=self.name(fix and fix.person), repaired_on=fix and fix.day,
            may_repair=self.named([owner]) if owner and x.status in ("open", "in-remediation") else [],
            obstacles=rules.issue_obstacles(r, self.book, x.id), closers=self.named(rules.issue_closers(r, self.book, x.id)))


def _said(c: Conclusion, words: dict[str, str]) -> ConclusionRow:
    return ConclusionRow(code=c.code, says=words[c.code], good=c.good, why=list(c.why), next=c.next, test=c.test)


def _view(request: Request, org: str, id: str) -> ControlView:
    look = Look(request, org)
    r, x = look.r, look.control(id)
    with request.app.state.db.connect() as conn:
        past = store.history(conn, org, id)
    return ControlView(
        **vars(look.row(x)), **{k: x[k] for k in ("objective", "evidence_needed", "category", "scope", "testing")},
        risks=look.named(y.id for y in r.linked(id, "mitigates")),
        applications=look.named(y.id for y in r.linked(id, "covers")),
        possible=list(rules.possible(r, x)), tests=[look.test(x, t) for t in reversed(r.tests) if t.control == id],
        evidence=[look.evidence(y) for y in r.linked(id, "shows", back=True)],
        issues=[look.issue(y) for y in rules.issues_of(r, id)], testers=look.named(rules.testers(r, id)),
        switchers=look.named(rules.switchers(r, id)),
        open_questions=[_question(r, q) for q in look.questions if q.record == id],
        history=[HistoryRow(**{k: h[k] for k in HistoryRow.model_fields}) for h in past])


def _control_of(request: Request, org: str, id: str, relation: str) -> str:
    """The control whose page is shown after a step about its evidence or issue."""
    with request.app.state.db.connect() as conn:
        r = store.load(conn, org)
    return next(x.id for x in r.linked(id, relation) if x.kind == "control")


# --- reading ---------------------------------------------------------------


@router.get("")
def overview(org: str, request: Request, account: Viewer) -> ControlSummary:
    """Every control with two separate conclusions, what does not fit, and the example rules for testing."""
    look = Look(request, org)
    r = look.r
    with request.app.state.db.connect() as conn:
        try:
            person, choose = access.acting_person(conn, org, account.username, None), False
        except Refused:
            person, choose = None, r.organisation.frozen_on is not None
    people = [x for x in r.of("identity") if x["type"] in ACCOUNTABLE and x.status == "active"]
    return ControlSummary(
        organisation=_organisation(r.organisation), acting_as=person, may_choose=choose,
        actors=[Actor(id=x.id, name=x.name, department=x["department"]) for x in people],
        controls=[look.row(x) for x in r.of("control")], questions=[_question(r, q) for q in look.questions],
        standard=Standard(questions=DESIGN_QUESTIONS, ways=WAYS, sample=SAMPLE, tolerated=TOLERATED, largest_file=LARGEST,
                          file_types=list(STARTS)),
        risks=look.named(x.id for x in r.of("risk") if x.status != "closed"),
        applications=look.named(x.id for x in r.of("application") if x.status != "retired"))


@router.get("/{id}")
def control(org: str, id: str, request: Request, _: Viewer) -> ControlView:
    """One control: what it is for, both conclusions with their reasons, tests, evidence, deficiencies and history."""
    return _view(request, org, id)


@router.get("/submissions/{id}/file", response_class=Response)
def file(org: str, id: LinkId, request: Request, _: Viewer) -> Response:
    """The file as it was handed in. Always as a download, never shown by the browser, because it comes from somebody else."""
    with request.app.state.db.connect() as conn:
        try:
            name, content = controls.file_of(conn, org, id)
        except store.Unknown as e:
            raise HTTPException(404, str(e)) from None
    ending = name.rsplit(".", 1)[1].lower()
    return Response(content, media_type="application/octet-stream", headers={
        "Content-Disposition": f'attachment; filename="evidence-{id}.{ending}"', "X-Content-Type-Options": "nosniff"})


@router.post("/{id}/tests/preview")
def preview(org: str, id: str, body: NewTest, request: Request, _: Viewer) -> ConclusionRow:
    """What this test would say today. Stores nothing."""
    look = Look(request, org)
    x = look.control(id)
    try:
        test = controls.checked_test(look.r, x, "", body.aspect, body.way, body.model_dump())
    except Refused as e:
        raise HTTPException(422, str(e)) from None
    return _said(controls.conclude(look.r, x, test), DESIGN if body.aspect == "design" else OPERATION)


# --- changing --------------------------------------------------------------


@router.post("", status_code=201)
def identify(org: str, body: NewControl, request: Request, account: Recorder) -> ControlView:
    """Describe a planned control, the risks it should reduce, and who answers for it. It lowers nothing yet."""
    values = {f.name: getattr(body, f.name) for f in KINDS["control"].fields}
    _act(request, org, account, body.acting, lambda *at: controls.identify(
        *at, body.id, body.name, values, body.risks, body.applications, body.owner, body.reason), "control.identified", body.id)
    return _view(request, org, body.id)


@router.post("/{id}/tests", status_code=201)
def test(org: str, id: str, body: NewTest, request: Request, account: Recorder) -> ControlView:
    """Hand in a test of the design or of the operation. You give answers and numbers, and the conclusion is calculated."""
    said = body.model_dump(exclude={"acting", "aspect", "way"})
    _act(request, org, account, body.acting, lambda *at: controls.record_test(*at, id, body.aspect, body.way, said),
         f"control.{body.aspect}.tested", id)
    return _view(request, org, id)


@router.post("/tests/{id}/decision")
def confirm(org: str, id: LinkId, body: Decision, request: Request, account: Recorder) -> ControlView:
    """Confirm or reject the test of somebody else."""
    found = _act(request, org, account, body.acting, lambda *at: controls.confirm(*at, id, body.agree, body.reason),
                 "control.test.confirmed" if body.agree else "control.test.rejected", str(id))
    return _view(request, org, found)


@router.post("/tests/{id}/issue", status_code=201)
def raise_issue(org: str, id: LinkId, body: NewIssue, request: Request, account: Recorder) -> ControlView:
    """Turn a confirmed deficiency into an issue with an owner and a date."""
    found = _act(request, org, account, body.acting, lambda *at: controls.raise_issue(
        *at, id, body.name, body.description, body.severity, body.owner, body.due, body.reason), "issue.raised", str(id))
    return _view(request, org, found)


@router.post("/issues/{id}/repair")
def repair(org: str, id: str, body: Acting, request: Request, account: Recorder) -> ControlView:
    """Say that a deficiency was put right. The issue stays open until a later test shows it."""
    _act(request, org, account, body.acting, lambda *at: controls.repair(*at, id, body.reason), "issue.repaired", id)
    return _view(request, org, _control_of(request, org, id, "concerns"))


@router.post("/issues/{id}/close")
def close_issue(org: str, id: str, body: Acting, request: Request, account: Recorder) -> ControlView:
    """Close an issue, because a later test shows that the deficiency is gone."""
    _act(request, org, account, body.acting, lambda *at: controls.close_issue(*at, id, body.reason), "issue.closed", id)
    return _view(request, org, _control_of(request, org, id, "concerns"))


@router.post("/{id}/evidence", status_code=201)
def ask(org: str, id: str, body: NewEvidence, request: Request, account: Recorder) -> ControlView:
    """Ask a named person for evidence about a period."""
    _act(request, org, account, body.acting, lambda *at: controls.ask(
        *at, id, body.id, body.name, body.description, body.period_start, body.period_end, body.due, body.owner, body.reason),
         "evidence.requested", body.id)
    return _view(request, org, id)


@router.post("/evidence/{id}/submissions", status_code=201)
def submit(org: str, id: str, body: NewSubmission, request: Request, account: Recorder) -> ControlView:
    """Hand in evidence: a small file, the place of the original, or both. It counts after somebody else has accepted it."""
    if (body.file is None) != (body.file_name is None):
        raise HTTPException(422, "a file needs a name and a content")
    try:
        content = (body.file_name, base64.b64decode(body.file, validate=True)) if body.file is not None else None
    except (binascii.Error, ValueError):
        raise HTTPException(422, "the file did not arrive completely") from None
    _act(request, org, account, body.acting, lambda *at: controls.submit(*at, id, body.content, body.reference, content),
         "evidence.submitted", id)
    return _view(request, org, _control_of(request, org, id, "shows"))


@router.post("/evidence/{id}/take")
def take(org: str, id: str, body: Acting, request: Request, account: Recorder) -> ControlView:
    """Say that you are reviewing this evidence."""
    _act(request, org, account, body.acting, lambda *at: controls.take(*at, id, body.reason), "evidence.review", id)
    return _view(request, org, _control_of(request, org, id, "shows"))


@router.post("/evidence/{id}/decision")
def review(org: str, id: str, body: Review, request: Request, account: Recorder) -> ControlView:
    """Accept evidence until a day, return it as incomplete, or reject it. Never your own."""
    _act(request, org, account, body.acting, lambda *at: controls.review(
        *at, id, body.outcome, body.reason, body.valid_until), f"evidence.{body.outcome}", id)
    return _view(request, org, _control_of(request, org, id, "shows"))


@router.post("/{id}/start")
def start(org: str, id: str, body: Acting, request: Request, account: Recorder) -> ControlView:
    """Put a planned control into operation. Its design must be shown to be good first."""
    _act(request, org, account, body.acting, lambda *at: controls.start(*at, id, body.reason), "control.started", id)
    return _view(request, org, id)


@router.post("/{id}/retire")
def retire(org: str, id: str, body: Acting, request: Request, account: Recorder) -> ControlView:
    """End a control. Ratings that rested on it become out of date."""
    _act(request, org, account, body.acting, lambda *at: controls.retire(*at, id, body.reason), "control.retired", id)
    return _view(request, org, id)
