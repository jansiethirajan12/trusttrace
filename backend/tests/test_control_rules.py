"""What may be said about a control. Each answer is made from the bank by changing one thing."""

from dataclasses import replace
from datetime import date, timedelta

import pytest
import sqlalchemy as sa
from sqlalchemy.pool import StaticPool

from trusttrace.db.engine import migrate
from trusttrace.governance import store
from trusttrace.governance.bank import ID, seed_bank
from trusttrace.governance.controls import rules
from trusttrace.governance.controls.model import DESIGN, OPERATION
from trusttrace.governance.controls.store import load_controls
from trusttrace.governance.questions import open_questions
from trusttrace.governance.risk.rules import may_conclude

EYES, REVIEW, SAMPLING = "control:four-eyes-release", "control:privileged-access-review", "control:conversation-sampling"
SUPPLIER, PROOF, LIMITS = "control:supplier-assurance", "control:statement-proofreading", "control:agent-tool-limits"
RELEASE = "control:release-approval"
RECORDS = "evidence:release-records-nov"
PLANTED = {
    ("control-failed", "contradiction", PROOF),
    ("deficiency-without-issue", "contradiction", PROOF),
    ("compensation-not-shown", "contradiction", "exception:agent-without-limits"),
    ("evidence-late", "overdue", REVIEW),
    ("operation-not-shown", "missing", REVIEW),
    ("operation-not-shown", "missing", SAMPLING),
    ("test-waiting", "missing", SAMPLING),
    ("operation-not-shown", "missing", SUPPLIER),
    ("design-not-shown", "missing", LIMITS),
}


@pytest.fixture(scope="module")
def bank():
    engine = sa.create_engine("sqlite://", poolclass=StaticPool)
    migrate(engine)
    with engine.begin() as conn:
        seed_bank(conn)
        return store.load(conn, ID), load_controls(conn, ID)


def with_test(r, control=EYES, aspect="operation", **changed):
    """The bank, if the last confirmed test of this control had said something else."""
    t = rules.latest(r, control, aspect)
    return replace(r, tests=tuple(replace(x, **changed) if x.id == t.id else x for x in r.tests))


def with_record(r, id, **changed):
    old = r.records[id]
    values = {**old.values, **{k: v for k, v in changed.items() if k != "status"}}
    return replace(r, records={**r.records, id: replace(old, status=changed.get("status", old.status), values=values)})


def without_tests(r, control):
    return replace(r, tests=tuple(t for t in r.tests if t.control != control))


def answers(r, control=EYES):
    x = r.records[control]
    return rules.design(r, x).code, rules.operation(r, x).code


def test_exactly_the_planted_gaps_are_found(bank):
    found = [(q.rule, q.nature, q.record) for q in rules.control_questions(*bank)]
    assert set(found) == PLANTED and len(found) == len(PLANTED)
    assert all(q.why and q.next for q in rules.control_questions(*bank))


def test_the_incomplete_access_review_is_not_concluded_and_says_what_is_next(bank):
    r, _ = bank
    now = rules.operation(r, r.records[REVIEW])
    assert now.code == "incomplete" and not now.good and "not concluded" in OPERATION[now.code]
    assert "neither a success nor a failure" in " ".join(now.why) and now.next.startswith(
        "Jonas Feld: provide the missing part"
    )
    assert may_conclude(r, r.records[REVIEW]) == ("not-shown",)


NO_PROOF = {"passed": 20, "failed": 0, "unknown": 11}


@pytest.mark.parametrize(("change", "code"), [
    (lambda r: r, "effective"),
    # the five answers of the brief
    (lambda r: with_test(r, passed=28, failed=3), "failed"),
    (lambda r: with_test(r, evidence=()), "missing"),
    (lambda r: with_test(r, **NO_PROOF), "incomplete"),
    (lambda r: with_test(r, passed=10), "too-few"),
    (lambda r: with_record(r, RECORDS, status="submitted"), "unverified"),
    # and what lies between them
    (lambda r: with_test(r, passed=30, failed=1), "partly"),
    (lambda r: with_test(r, way="inquiry"), "too-few"),
    (lambda r: with_test(r, period_start=date(2026, 10, 1)), "incomplete"),
    (lambda r: with_record(r, RECORDS, period_end=date(2026, 11, 20)), "incomplete"),
    (lambda r: with_record(r, RECORDS, status="incomplete"), "incomplete"),
    (lambda r: with_record(r, RECORDS, status="requested"), "missing"),
    (lambda r: with_record(r, RECORDS, status="rejected"), "unverified"),
    (lambda r: with_record(r, RECORDS, valid_until=date(2026, 11, 30)), "unverified"),
    (lambda r: with_record(r, EYES, status="proposed"), "not-in-use"),
    (lambda r: with_record(r, EYES, status="retired"), "not-in-use"),
    (lambda r: without_tests(r, EYES), "too-few"),
    (lambda r: with_record(without_tests(r, EYES), RECORDS, status="submitted"), "unverified"),
    (lambda r: replace(without_tests(r, EYES), links=()), "missing"),
])  # fmt: skip
def test_each_state_has_its_own_answer(bank, change, code):
    r = change(bank[0])
    now = rules.operation(r, r.records[EYES])
    assert now.code == code and now.why and now.good == (code == "effective")
    assert bool(now.next) == (code not in ("effective", "not-in-use") or r.records[EYES].status == "proposed")
    usable = {"effective": ("effective", "partly", "not-shown"), "partly": ("partly", "not-shown"), "failed": ("failed",)}
    assert may_conclude(r, r.records[EYES]) == usable.get(code, ("not-shown",))


def test_a_shown_failure_does_not_disappear_with_its_evidence(bank):
    r = with_test(bank[0], passed=20, failed=3, unknown=8, evidence=())
    assert answers(r)[1] == "failed"


def test_the_result_becomes_too_old_by_itself(bank):
    r = with_record(bank[0], RECORDS, valid_until=date(2029, 1, 1))
    last = date(2026, 11, 30) + timedelta(days=365)
    for day, code in ((last, "effective"), (last + timedelta(days=1), "unverified")):
        assert answers(replace(r, organisation=replace(r.organisation, frozen_on=day)))[1] == code


def test_good_design_and_operation_do_not_replace_each_other(bank):
    r, _ = bank
    assert answers(r, PROOF) == ("adequate", "failed")  # good design and failed operation
    untested = replace(r, tests=tuple(t for t in r.tests if t.aspect == "design"), links=())
    assert answers(untested, EYES) == ("adequate", "missing")  # good design and no test
    only_used = replace(r, tests=tuple(t for t in r.tests if t.aspect == "operation"))
    assert answers(only_used) == ("not-assessed", "effective")
    for x in (untested, only_used):
        assert may_conclude(x, x.records[EYES]) == ("not-shown",)


def design_with(r, **said):
    t = rules.latest(r, EYES, "design")
    return with_test(
        r, aspect="design", answers={**t.answers, **{k: {"answer": v, "reason": "because"} for k, v in said.items()}}
    )


@pytest.mark.parametrize(("change", "code"), [
    (lambda r: design_with(r, person="no"), "inadequate"),
    (lambda r: design_with(r, person="unknown"), "unclear"),
    (lambda r: design_with(r, person="unknown", often="no"), "inadequate"),
    (lambda r: with_record(r, EYES, frequency="yearly"), "outdated"),
    (lambda r: with_test(r, aspect="design", day=date(2024, 11, 30)), "outdated"),
    (lambda r: with_record(r, EYES, scope="Something else"), "adequate"),
])  # fmt: skip
def test_the_design_has_its_own_answers(bank, change, code):
    r = change(bank[0])
    now = rules.design(r, r.records[EYES])
    assert (now.code, now.good, bool(now.next)) == (code, code == "adequate", code != "adequate") and code in DESIGN
    assert answers(r)[1] == "effective"  # the operation does not notice


def test_an_unconfirmed_test_changes_nothing(bank):
    r = with_test(bank[0], decided_by=None, confirmed=None)
    assert answers(r)[1] == "too-few"
    assert answers(with_test(bank[0], confirmed=False))[1] == "too-few"


def test_a_control_without_owner_risk_or_evidence_is_asked_about(bank):
    r, _ = bank
    for field, gone, rule in (
        ("owners", lambda o: o.record == EYES, "no-owner"),
        ("links", lambda x: x.source == EYES and x.relation == "mitigates", "control-without-purpose"),
        ("links", lambda x: x.target == EYES and x.relation == "shows", "control-not-shown"),
    ):
        less = replace(r, **{field: type(getattr(r, field))(x for x in getattr(r, field) if not gone(x))})
        assert rule not in {q.rule for q in open_questions(r) if q.record == EYES}
        assert rule in {q.rule for q in open_questions(less) if q.record == EYES}


def test_nobody_judges_their_own_work(bank):
    r, _ = bank
    assert "human:katya-moreno" not in rules.testers(r, EYES)
    for t in r.tests:
        assert not {t.person, r.owner(t.control, "control")} & set(rules.deciders_of(r, t))
        assert t.decided_by is None or t.decided_by in rules.deciders_of(r, t)
    assert rules.reviewers(r, "evidence:access-review-q3", "human:jonas-feld") == ["human:amara-diallo"]
