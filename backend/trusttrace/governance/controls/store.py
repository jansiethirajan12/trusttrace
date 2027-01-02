"""The steps of control assurance: ask for evidence, hand it in, review it, test, confirm, raise an issue, repair, close.

Two steps about the same control or the same evidence never run at the same time: each one first locks that record.
"""

from __future__ import annotations

from datetime import date

import sqlalchemy as sa

from .. import store
from ..model import LEVELS, Record, Refused, Register
from ..risk.store import _actor, _allowed, _as, _find, _note, _rows
from ..store import Conflict, Unknown
from . import tables as t
from .files import checked_file
from .model import ANSWERS, ASPECTS, DESIGN_QUESTIONS, SAMPLE, WAYS, ControlBook, ControlTest, Fix, Submission
from .rules import (
    aspect_of,
    controls_of,
    deciders_of,
    deficient,
    described,
    design,
    issue_closers,
    issue_obstacles,
    issues_of,
    judge_design,
    judge_operation,
    reviewers,
    submitters,
    switchers,
    testers,
    waiting,
)


def load_controls(conn: sa.Connection, org: str) -> ControlBook:
    """The files themselves stay in the database until somebody asks for one."""
    s = t.submissions.c
    wanted = [c for c in s if c.name != "file"]
    return ControlBook(
        tuple(_as(Submission, x) for x in conn.execute(sa.select(*wanted).where(s.org == org).order_by(s.id))),
        tuple(_as(Fix, x) for x in _rows(conn, t.fixes, org)),
    )


def _status(conn, org: str, x: Record, status: str) -> None:
    c = store.t.records.c
    conn.execute(sa.update(store.t.records).where(c.org == org, c.id == x.id).values(status=status, version=x.version + 1))


def _details(conn, org: str, x: Record, **values) -> None:
    table = store.t.details[x.kind]
    conn.execute(sa.update(table).where(table.c.org == org, table.c.id == x.id).values(**values))


def _locked(conn, org: str, kind: str, id: str, person: str) -> tuple[Register, ControlBook, Record]:
    store.lock(conn, org, id, kind)
    r = store.load(conn, org)
    _actor(r, person)
    if kind == "evidence" and not r.linked(id, "shows"):
        raise Refused("this evidence is not connected to a control")
    return r, load_controls(conn, org), r.records[id]


# --- evidence ---------------------------------------------------------------


def ask(
    conn, org: str, by: str, person: str, control: str, id: str, name: str, what: str,
    start: date, end: date, due: date, owner: str, reason: str,
) -> None:  # fmt: skip
    """Asks a named person for evidence about a period, until a day."""
    r, _, x = _locked(conn, org, "control", control, person)
    if x.status == "retired":
        raise Refused("this control is no longer performed")
    if due < r.today:
        raise Refused("it cannot be wanted by a day in the past")
    if start > r.today:
        raise Refused("the period has not started yet")
    values = {"description": what, "period_start": start, "period_end": end, "due": due}
    store.create(conn, org, by, "evidence", id, name, values, reason)
    store.connect(conn, org, by, id, "shows", control, reason)
    store.give_ownership(conn, org, by, id, "evidence", owner, reason)
    _note(conn, org, by, person, "evidence requested", control, reason, {"evidence": id, "due": due})


def submit(
    conn, org: str, by: str, person: str, evidence: str, content: str, reference: str | None, file: tuple[str, bytes] | None
) -> None:  # fmt: skip
    """Hands in evidence: a file, the place of the original, or both. Nothing counts before somebody else has accepted it."""
    content = store._reason(content)
    r, book, x = _locked(conn, org, "evidence", evidence, person)
    if x.status not in ("requested", "incomplete", "rejected"):
        raise Conflict(f"this evidence is {x.state(r.today).replace('-', ' ')}. Ask for new evidence instead")
    _allowed(r, submitters(r, evidence), person, "hand in this evidence")
    reference = (reference or "").strip() or None
    if reference:
        reference = store._reason(reference)
    stored = checked_file(*file) if file else {}
    if not reference and not stored:
        raise Refused("add a file, or say where the original is")
    store._insert(
        conn,
        sa.insert(t.submissions).values(
            org=org, evidence=evidence, content=content, reference=reference, person=person, day=r.today, **stored
        ),
        "a submission already waits for its review",
    )
    _status(conn, org, x, "submitted")
    _details(conn, org, x, remark=None)
    after = {"status": "submitted", "file": stored.get("file_name"), "sha256": stored.get("sha256"), "reference": reference}
    _note(conn, org, by, person, "evidence submitted", evidence, content, {k: v for k, v in after.items() if v})


def take(conn, org: str, by: str, person: str, evidence: str, reason: str) -> None:
    """Says that somebody is looking at it. Only tells the others; whoever may review can still decide."""
    reason = store._reason(reason)
    r, book, x = _locked(conn, org, "evidence", evidence, person)
    if x.status != "submitted":
        raise Conflict("only evidence that was handed in can be reviewed")
    _allowed(r, _reviewers(r, book, evidence), person, "review this evidence")
    _status(conn, org, x, "under-review")
    _note(conn, org, by, person, "review started", evidence, reason, {"status": "under-review"})


def _reviewers(r: Register, book: ControlBook, evidence: str) -> list[str]:
    last = book.latest(evidence)
    return reviewers(r, evidence, last and last.person)


def review(
    conn, org: str, by: str, person: str, evidence: str, outcome: str, remark: str, valid_until: date | None
) -> None:  # fmt: skip
    """Accepts, returns as incomplete, or rejects. Accepted evidence always stops counting one day."""
    remark = store._reason(remark)
    r, book, x = _locked(conn, org, "evidence", evidence, person)
    if x.status not in ("submitted", "under-review"):
        raise Conflict("only evidence that was handed in can be reviewed")
    _allowed(r, _reviewers(r, book, evidence), person, "decide on this evidence")
    if outcome not in ("accepted", "incomplete", "rejected"):
        raise Refused("evidence is accepted, incomplete or rejected")
    if outcome == "accepted":
        if x["period_start"] is None or x["period_end"] is None:
            raise Refused("nobody has said which period it is about")
        if x["period_end"] > r.today:
            raise Refused("its period is not over yet")
        if valid_until is None or valid_until < r.today or (valid_until - x["period_end"]).days > 731:
            raise Refused("say until when it counts: not in the past, and two years after its period at most")
    elif valid_until is not None:
        raise Refused("only accepted evidence counts until a day")
    last = book.latest(evidence)
    if last and last.outcome is None:
        conn.execute(
            sa.update(t.submissions)
            .where(t.submissions.c.org == org, t.submissions.c.id == last.id)
            .values(decided_by=person, outcome=outcome, remark=remark, decided_on=r.today)
        )
    _status(conn, org, x, outcome)
    _details(conn, org, x, remark=remark, valid_until=valid_until)
    _note(conn, org, by, person, f"evidence {outcome}", evidence, remark, {"status": outcome, "valid_until": valid_until})


def file_of(conn, org: str, id: int) -> tuple[str, bytes]:
    row = _find(conn, t.submissions, org, id, "submission")
    if row.file is None:
        raise Unknown(f"submission {id} has no file")
    return row.file_name, row.file


# --- tests ------------------------------------------------------------------


def checked_test(r: Register, x: Record, person: str, aspect: str, way: str, said: dict) -> ControlTest:
    """A test as it would be stored. Used for the preview as well, so both say the same."""
    if aspect not in ASPECTS or way not in WAYS:
        raise Refused(f"a test is about {' or '.join(ASPECTS)}, and done by {', '.join(WAYS)}")
    if x.status == "retired":
        raise Refused("this control is no longer performed")
    empty = dict.fromkeys(("period_start", "period_end", "population", "passed", "failed", "unknown", "needed"))
    values, answers, evidence = empty, {}, ()
    if aspect == "design":
        answers = said["answers"]
        if set(answers) != set(DESIGN_QUESTIONS) or not all(a["answer"] in ANSWERS for a in answers.values()):
            raise Refused("answer each of the five questions about the design with yes, no or unknown")
        answers = {k: {"answer": answers[k]["answer"], "reason": store._reason(answers[k]["reason"])} for k in DESIGN_QUESTIONS}
    else:
        if x.status != "in-operation":
            raise Refused("only a control in operation can be tested for how it works")
        start, end, population = said["period_start"], said["period_end"], said["population"]
        passed, failed, unknown = said["passed"], said["failed"], said["unknown"]
        if start > end or end > r.today:
            raise Refused("the period must be over, and start before it ends")
        if min(passed, failed, unknown) < 0 or not 1 <= passed + failed + unknown <= population:
            raise Refused("at least one case was looked at, and never more than there were")
        about = {e.id for e in r.linked(x.id, "shows", back=True)}
        evidence = tuple(dict.fromkeys(said["evidence"]))
        for e in evidence:
            if e not in about:
                raise Refused(f"{e} is not connected to this control as evidence")
            e = r.records[e]
            if (e["period_start"] and e["period_start"] > end) or (e["period_end"] and e["period_end"] < start):
                raise Refused(f"'{e.name}' is about another period")
        needed = min(SAMPLE[x["frequency"]], population)
        values = dict(
            period_start=start,
            period_end=end,
            population=population,
            passed=passed,
            failed=failed,
            unknown=unknown,
            needed=needed,
        )
    return ControlTest(0, x.id, aspect, way, said["procedure"], said["finding"], answers, described(x), **values,
                       evidence=evidence, person=person, day=r.today)  # fmt: skip


def conclude(r: Register, x: Record, test: ControlTest):
    """What this test alone would say today."""
    return judge_design(r, x, test) if test.aspect == "design" else judge_operation(r, x, test)


def record_test(conn, org: str, by: str, person: str, control: str, aspect: str, way: str, said: dict) -> int:
    """Stores what was found. It counts as soon as somebody else has confirmed it."""
    said = {**said, "procedure": store._reason(said["procedure"]), "finding": store._reason(said["finding"])}
    r, _, x = _locked(conn, org, "control", control, person)
    if waiting(r, control, aspect):
        raise Conflict("a test already waits to be confirmed")
    _allowed(r, testers(r, control), person, "test a control they answer for")
    test = checked_test(r, x, person, aspect, way, said)
    values = {c.name: getattr(test, c.name) for c in t.tests.c if c.name not in ("id", "org") and hasattr(test, c.name)}
    id = store._insert(
        conn, sa.insert(t.tests).values(org=org, **values), "a test already waits to be confirmed"
    ).inserted_primary_key[0]
    for e in test.evidence:
        conn.execute(sa.insert(t.test_evidence).values(org=org, test=id, evidence=e))
    _note(
        conn, org, by, person, f"{aspect} tested", control, test.finding, {"test": id, "would say": conclude(r, x, test).code}
    )
    return id


def _test(r: Register, id: int) -> ControlTest:
    return next(x for x in r.tests if x.id == id)


def confirm(conn, org: str, by: str, person: str, id: int, agree: bool, reason: str) -> str:
    """A second person agrees with the test or not. Returns the control."""
    reason = store._reason(reason)
    control = _find(conn, t.tests, org, id, "test").control
    r, book, x = _locked(conn, org, "control", control, person)
    test = _test(r, id)
    if test.confirmed is not None:
        raise Conflict("this test is already decided")
    _allowed(r, deciders_of(r, test), person, "decide on this test")
    if agree and test.described != described(x):
        raise Refused("the control was changed after the test. Reject it and test again")
    conn.execute(
        sa.update(t.tests)
        .where(t.tests.c.org == org, t.tests.c.id == id)
        .values(decided_by=person, confirmed=agree, decision_reason=reason, decided_on=r.today)
    )
    done = f"{test.aspect} test {'confirmed' if agree else 'rejected'}"
    _note(conn, org, by, person, done, control, reason, {"test": id})
    if agree and not conclude(r, x, test).good:  # the repair did not hold, so the work goes on
        for issue in issues_of(r, control):
            fix = book.fix(issue.id)
            if issue.status == "awaiting-validation" and aspect_of(r, issue.id) == test.aspect and test.id > fix.tests_then:
                _status(conn, org, issue, "in-remediation")
                _note(conn, org, by, person, "repair not shown", issue.id, reason, {"status": "in-remediation", "test": id})
    return control


# --- deficiencies -----------------------------------------------------------


def raise_issue(
    conn, org: str, by: str, person: str, test: int, name: str, description: str, severity: str, owner: str,
    due: date, reason: str,
) -> str:  # fmt: skip
    """Turns a confirmed deficiency into an issue with an owner and a date, connected to the control and its risks."""
    control = _find(conn, t.tests, org, test, "test").control
    r, _, x = _locked(conn, org, "control", control, person)
    found = _test(r, test)
    if not deficient(r, found):
        raise Refused("only a confirmed test that found something wrong leads to an issue")
    if found.issue:
        raise Conflict("an issue was already raised from this test")
    if severity not in LEVELS:
        raise Refused(f"the severity is one of: {', '.join(LEVELS)}")
    if due < r.today:
        raise Refused("it cannot be due in the past")
    id = f"issue:test-{test}"
    store.create(conn, org, by, "issue", id, name, {"description": description, "severity": severity, "due": due}, reason)
    store.connect(conn, org, by, id, "concerns", control, reason)
    for risk in r.linked(control, "mitigates"):
        if risk.status != "closed":
            store.connect(conn, org, by, id, "concerns", risk.id, reason)
    store.give_ownership(conn, org, by, id, "issue", owner, reason)
    conn.execute(sa.update(t.tests).where(t.tests.c.org == org, t.tests.c.id == test).values(issue=id))
    _note(conn, org, by, person, "issue raised", control, reason, {"issue": id, "test": test})
    return control


def _issue(conn, org: str, issue: str, person: str) -> tuple[Register, ControlBook, Record, list[Record]]:
    """Locks the controls first, in a fixed order, so that two steps can never wait for each other."""
    row = store._row(conn, org, issue)
    if row.kind != "issue":
        raise Unknown(f"no issue called {issue}")
    for c in sorted(c.id for c in controls_of(store.load(conn, org), issue)):
        store.lock(conn, org, c, "control")
    r, book, x = _locked(conn, org, "issue", issue, person)
    controls = controls_of(r, issue)
    if not controls:
        raise Refused("this issue is not about a control")
    return r, book, x, controls


def repair(conn, org: str, by: str, person: str, issue: str, what: str) -> None:
    """The person responsible says that it was put right. Only a later test can show it."""
    what = store._reason(what)
    r, _, x, controls = _issue(conn, org, issue, person)
    if x.status not in ("open", "in-remediation"):
        raise Conflict(f"this issue is {x.status.replace('-', ' ')}")
    owner = r.owner(issue, "issue")
    _allowed(r, [owner] if owner else [], person, "say that this was put right")
    newest = max((y.id for y in r.tests), default=0)
    conn.execute(sa.insert(t.fixes).values(org=org, issue=issue, what=what, person=person, day=r.today, tests_then=newest))
    _status(conn, org, x, "awaiting-validation")
    _note(conn, org, by, person, "said to be put right", issue, what, {"status": "awaiting-validation"})


def close_issue(conn, org: str, by: str, person: str, issue: str, reason: str) -> None:
    """Somebody independent closes it, because a later test shows that the deficiency is gone."""
    reason = store._reason(reason)
    r, book, x, _ = _issue(conn, org, issue, person)
    if why := issue_obstacles(r, book, issue):
        raise Refused(f"it cannot be closed: {'; '.join(why)}")
    _allowed(r, issue_closers(r, book, issue), person, "close this issue")
    _status(conn, org, x, "closed")
    _note(conn, org, by, person, "issue closed", issue, reason, {"status": "closed"})


# --- the life of a control --------------------------------------------------


def identify(
    conn, org: str, by: str, person: str, id: str, name: str, values: dict, risks: list[str], applications: list[str],
    owner: str, reason: str,
) -> None:  # fmt: skip
    """Describes a planned control together with the risks it should reduce and who answers for it."""
    _actor(store.load(conn, org), person)
    if not risks:
        raise Refused("say which risk it should reduce")
    store.create(conn, org, by, "control", id, name, values, reason)
    for relation, targets in (("mitigates", risks), ("covers", applications)):
        for target in dict.fromkeys(targets):
            store.connect(conn, org, by, id, relation, target, reason)
    store.give_ownership(conn, org, by, id, "control", owner, reason)


def start(conn, org: str, by: str, person: str, control: str, reason: str) -> None:
    """Puts a planned control into operation. It lowers a risk only after its operation was tested."""
    reason = store._reason(reason)
    r, _, x = _locked(conn, org, "control", control, person)
    if x.status != "proposed":
        raise Conflict("only a planned control can be put into operation")
    _allowed(r, switchers(r, control), person, "put this control into operation")
    if not (now := design(r, x)).good:
        raise Refused(f"its design is not shown to be good: {' '.join(now.why)}")
    _status(conn, org, x, "in-operation")
    _note(conn, org, by, person, "put into operation", control, reason, {"status": "in-operation"})


def retire(conn, org: str, by: str, person: str, control: str, reason: str) -> None:
    """Ends a control. Ratings that rested on it become out of date by themselves."""
    reason = store._reason(reason)
    r, _, x = _locked(conn, org, "control", control, person)
    if x.status == "retired":
        raise Conflict("this control is already retired")
    _allowed(r, switchers(r, control), person, "retire this control")
    _status(conn, org, x, "retired")
    _note(conn, org, by, person, "retired", control, reason, {"status": "retired"})
