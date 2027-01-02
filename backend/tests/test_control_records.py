"""The life of a control and its evidence against a real database, on SQLite and PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
import sqlalchemy as sa
from conftest import needs_postgres
from dbtools import empty_database

from trusttrace.db.engine import migrate
from trusttrace.governance import store
from trusttrace.governance.bank import ID, TODAY, seed_bank
from trusttrace.governance.controls import rules
from trusttrace.governance.controls import store as controls
from trusttrace.governance.controls import tables as t
from trusttrace.governance.controls.model import DESIGN_QUESTIONS
from trusttrace.governance.model import Refused
from trusttrace.governance.risk import store as risks
from trusttrace.governance.risk.rules import may_conclude
from trusttrace.governance.risk.rules import today as rating_today
from trusttrace.manage import add_bank

WHY = "because of a test"
D = date
SOFIA, AMARA, JONAS, HENRIK = "human:sofia-lind", "human:amara-diallo", "human:jonas-feld", "human:henrik-solberg"
KATYA, TOBIAS, NORA, LUKAS = "human:katya-moreno", "human:tobias-renner", "human:nora-aziz", "human:lukas-brandt"
EYES, REVIEW, SAMPLING = "control:four-eyes-release", "control:privileged-access-review", "control:conversation-sampling"
SUPPLIER, PROOF, LIMITS = "control:supplier-assurance", "control:statement-proofreading", "control:agent-tool-limits"
ACCESS_Q3, SAMPLE_47, RECORDS = "evidence:access-review-q3", "evidence:conversation-sample-w47", "evidence:release-records-nov"
ADMINS = "risk:privileged-misuse"


@pytest.fixture
def bank(db):
    with db.begin() as conn:
        seed_bank(conn)
    return db


@pytest.fixture(scope="module", params=["sqlite", pytest.param("postgres", marks=needs_postgres)])
def unchanged(request, tmp_path_factory):
    """One bank for every test in which the step is refused."""
    with empty_database(request.param, tmp_path_factory.mktemp("db")) as engine:
        migrate(engine)
        with engine.begin() as conn:
            seed_bank(conn)
        yield engine


def do(bank, step, *args, **kw):
    with bank.begin() as conn:
        return step(conn, ID, "sam", *args, **kw)


def look(bank):
    with bank.connect() as conn:
        return store.load(conn, ID), controls.load_controls(conn, ID)


def says(bank, control, aspect="operation"):
    r, _ = look(bank)
    return getattr(rules, aspect)(r, r.records[control]).code


def status(bank, id):
    r, _ = look(bank)
    return r.records[id].state(r.today)


def plan(**said):
    return {
        "procedure": WHY,
        "finding": WHY,
        "answers": {k: {"answer": said.get(k, "yes"), "reason": WHY} for k in DESIGN_QUESTIONS},
    }


def work(start, end, population, passed, failed=0, unknown=0, evidence=()):
    return {
        "procedure": WHY,
        "finding": WHY,
        "period_start": start,
        "period_end": end,
        "population": population,
        "passed": passed,
        "failed": failed,
        "unknown": unknown,
        "evidence": list(evidence),
    }


Q3 = (D(2026, 7, 1), D(2026, 9, 30))


def checked(bank, control, by, other, aspect, said, way="inspection"):
    id = do(bank, controls.record_test, by, control, aspect, way, said)
    do(bank, controls.confirm, other, id, True, WHY)
    return id


# --- the whole way ----------------------------------------------------------


def test_from_incomplete_evidence_to_a_risk_that_may_be_lowered(bank):
    """The example of the brief: the review is neither called failed nor working, until somebody provides the missing part."""
    assert says(bank, REVIEW) == "incomplete"
    do(
        bank,
        controls.submit,
        JONAS,
        ACCESS_Q3,
        "All 22 accounts, with a decision each",
        None,
        ("review.csv", b"account;decision\n"),
    )
    assert status(bank, ACCESS_Q3) == "submitted" and says(bank, REVIEW) == "incomplete"
    do(bank, controls.take, AMARA, ACCESS_Q3, WHY)
    assert status(bank, ACCESS_Q3) == "under-review"
    do(bank, controls.review, AMARA, ACCESS_Q3, "accepted", "Complete", D(2027, 3, 31))
    assert says(bank, REVIEW) == "incomplete"  # good evidence does not repair an old test
    checked(bank, REVIEW, TOBIAS, AMARA, "operation", work(*Q3, 22, 22, evidence=[ACCESS_Q3]))
    assert says(bank, REVIEW) == "effective"
    r, book = look(bank)
    assert may_conclude(r, r.records[REVIEW])[0] == "effective"
    with bank.connect() as conn:  # the confirmed rating of the risk was not touched by any of this
        ratings = risks.load_risks(conn, ID)
        assert controls.file_of(conn, ID, book.latest(ACCESS_Q3).id) == ("review.csv", b"account;decision\n")
        past = [h["action"] for h in store.history(conn, ID, ACCESS_Q3)]
    assert ratings.current(ADMINS).residual == "moderate"
    assert {"evidence submitted", "review started", "evidence accepted"} <= set(past)


def test_a_deficiency_until_a_later_test_shows_that_it_is_gone(bank):
    r, _ = look(bank)
    failed = rules.latest(r, PROOF, "operation").id
    do(
        bank,
        controls.raise_issue,
        AMARA,
        failed,
        "Statements sent unchecked",
        "Signed too late",
        "medium",
        SOFIA,
        D(2026, 12, 20),
        WHY,
    )
    issue = f"issue:test-{failed}"
    r, _ = look(bank)
    assert r.owner(issue, "issue") == SOFIA and [c.id for c in rules.controls_of(r, issue)] == [PROOF]
    assert "deficiency-without-issue" not in {q.rule for q in rules.control_questions(*look(bank))}
    with pytest.raises(Refused, match="nobody has said"):
        do(bank, controls.close_issue, AMARA, issue, WHY)
    do(bank, controls.repair, SOFIA, issue, "Printing now waits for the signature")
    assert status(bank, issue) == "awaiting-validation" and says(bank, PROOF) == "failed"
    with pytest.raises(Refused, match="has not been tested since"):
        do(bank, controls.close_issue, AMARA, issue, WHY)

    sheet = "evidence:proof-sheet-dec"
    do(
        bank,
        controls.ask,
        AMARA,
        PROOF,
        sheet,
        "Proof sheet December",
        "The signed sheet",
        D(2026, 12, 1),
        TODAY,
        D(2026, 12, 9),
        SOFIA,
        WHY,
    )
    do(bank, controls.submit, SOFIA, sheet, "Signed before printing", "Folder 12", None)
    do(bank, controls.review, JONAS, sheet, "accepted", "Read", D(2027, 2, 1))
    now = (TODAY, TODAY)
    checked(bank, PROOF, TOBIAS, AMARA, "operation", work(*now, 1, 0, 1, evidence=[sheet]))  # the repair did not hold
    assert status(bank, issue) == "in-remediation"
    do(bank, controls.repair, SOFIA, issue, "The printer now refuses unsigned sheets")
    with pytest.raises(Refused, match="has not been tested since"):  # the test before this repair does not count
        do(bank, controls.close_issue, AMARA, issue, WHY)
    checked(bank, PROOF, TOBIAS, AMARA, "operation", work(*now, 1, 1, evidence=[sheet]))
    with pytest.raises(Refused, match="Possible: Amara Diallo, Jonas Feld"):
        do(bank, controls.close_issue, SOFIA, issue, WHY)
    do(bank, controls.close_issue, JONAS, issue, "Shown by the new test")
    assert status(bank, issue) == "closed" and says(bank, PROOF) == "effective"


def test_a_test_about_the_time_before_the_repair_does_not_close_an_issue(bank):
    issue = "issue:incomplete-access-review"  # it did not come from a test, but it is about a control
    do(bank, controls.submit, JONAS, ACCESS_Q3, "All 22", "Archive", None)
    do(bank, controls.review, AMARA, ACCESS_Q3, "accepted", "Complete", D(2027, 3, 31))
    do(bank, controls.repair, JONAS, issue, "The 8 accounts were reviewed")
    checked(bank, REVIEW, TOBIAS, AMARA, "operation", work(*Q3, 22, 22, evidence=[ACCESS_Q3]))
    with pytest.raises(Refused, match="about the time before"):
        do(bank, controls.close_issue, AMARA, issue, WHY)


def test_a_planned_control_starts_only_with_a_good_design(bank):
    with pytest.raises(Refused, match="not shown to be good: Nobody has assessed"):
        do(bank, controls.start, JONAS, LIMITS, WHY)
    checked(bank, LIMITS, TOBIAS, JONAS, "design", plan(reaction="no"))
    with pytest.raises(Refused, match="what happens when it finds something wrong"):
        do(bank, controls.start, JONAS, LIMITS, WHY)
    checked(bank, LIMITS, TOBIAS, JONAS, "design", plan())
    do(bank, controls.start, JONAS, LIMITS, WHY)
    assert status(bank, LIMITS) == "in-operation" and says(bank, LIMITS) == "missing"  # started is not shown
    r, _ = look(bank)
    assert may_conclude(r, r.records[LIMITS]) == ("not-shown",)


def test_changing_or_retiring_a_control_makes_what_rests_on_it_out_of_date(bank):
    r, _ = look(bank)
    do(bank, store.change, EYES, r.records[EYES].version, {"frequency": "weekly"}, WHY)
    assert says(bank, EYES, "design") == "outdated"
    with bank.connect() as conn:
        r, book = store.load(conn, ID), risks.load_risks(conn, ID)
    now = rating_today(r, book, book.current(ADMINS))
    assert now.rating.residual == "high" and any("Two people release" in x for x in now.outdated)
    do(bank, controls.retire, JONAS, EYES, WHY)
    assert status(bank, EYES) == "retired" and says(bank, EYES) == "not-in-use"


def test_a_new_control_is_connected_and_owned_from_the_start(bank):
    values = {"objective": "x", "nature": "detective", "frequency": "daily", "evidence_needed": "a list", "scope": "all"}
    do(bank, controls.identify, TOBIAS, "control:cloud-watch", "Watch the cloud", values, ["risk:cloud-concentration"],
       ["app:fraud-screen"], HENRIK, WHY)  # fmt: skip
    r, _ = look(bank)
    assert r.owner("control:cloud-watch", "control") == HENRIK and status(bank, "control:cloud-watch") == "proposed"
    with pytest.raises(store.Unknown):
        do(bank, controls.identify, TOBIAS, "control:half", "Half", values, ["risk:none"], [], HENRIK, WHY)
    assert "control:half" not in look(bank)[0].records


def test_a_rejected_test_stays_on_record_and_changes_nothing(bank):
    id = do(
        bank, controls.record_test, TOBIAS, EYES, "operation", "inspection", work(D(2026, 11, 1), D(2026, 11, 30), 31, 20, 11)
    )
    do(bank, controls.confirm, AMARA, id, False, "Counted wrongly")
    assert says(bank, EYES) == "effective" and len(rules.tests_of(look(bank)[0], EYES, "operation")) == 2


def test_rejected_evidence_can_be_handed_in_again_and_every_version_stays(bank):
    do(bank, controls.review, AMARA, SAMPLE_47, "rejected", "Another week", None)
    assert status(bank, SAMPLE_47) == "rejected"
    do(bank, controls.submit, SOFIA, SAMPLE_47, "The right week", "Archive", None)
    do(bank, controls.review, JONAS, SAMPLE_47, "incomplete", "10 judgements are missing", None)
    _, book = look(bank)
    assert [s.outcome for s in book.submissions if s.evidence == SAMPLE_47] == ["rejected", "incomplete"]


# --- what is refused --------------------------------------------------------

NOV = (D(2026, 11, 1), D(2026, 11, 30))


@pytest.mark.parametrize(("who", "control", "aspect", "way", "said", "text"), [
    (KATYA, EYES, "operation", "inspection", work(*NOV, 31, 31), "may not test a control they answer for"),
    (NORA, EYES, "operation", "inspection", work(*NOV, 31, 31), "only an active employee"),
    ("human:oliver-kent", EYES, "operation", "inspection", work(*NOV, 31, 31), "only an active employee"),
    ("agent:customer-assist", EYES, "operation", "inspection", work(*NOV, 31, 31), "only an active employee"),
    (TOBIAS, EYES, "operation", "guessing", work(*NOV, 31, 31), "done by"),
    (TOBIAS, EYES, "luck", "inspection", work(*NOV, 31, 31), "a test is about"),
    (TOBIAS, LIMITS, "operation", "inspection", work(*NOV, 31, 31), "only a control in operation"),
    (TOBIAS, EYES, "operation", "inspection", work(*NOV, 30, 31), "never more than there were"),
    (TOBIAS, EYES, "operation", "inspection", work(*NOV, 30, 0), "at least one case"),
    (TOBIAS, EYES, "operation", "inspection", work(*NOV, 30, 32, -2), "at least one case"),
    (TOBIAS, EYES, "operation", "inspection", work(D(2026, 11, 1), D(2026, 12, 2), 31, 31), "period must be over"),
    (TOBIAS, EYES, "operation", "inspection", work(D(2026, 11, 30), D(2026, 11, 1), 31, 31), "period must be over"),
    (TOBIAS, EYES, "operation", "inspection", work(*NOV, 31, 31, evidence=[ACCESS_Q3]), "not connected to this control"),
    (TOBIAS, EYES, "operation", "inspection", work(*Q3, 31, 31, evidence=[RECORDS]), "about another period"),
    (TOBIAS, EYES, "operation", "inspection", {**work(*NOV, 31, 31), "finding": " "}, "say why"),
    (TOBIAS, EYES, "design", "inspection", {**plan(), "answers": {}}, "each of the five questions"),
    (TOBIAS, EYES, "design", "inspection", plan(cause="maybe"), "each of the five questions"),
])  # fmt: skip
def test_tests_that_are_refused(unchanged, who, control, aspect, way, said, text):
    with pytest.raises(Refused, match=text):
        do(unchanged, controls.record_test, who, control, aspect, way, said)


@pytest.mark.parametrize(("step", "args", "text"), [
    (controls.submit, (SOFIA, ACCESS_Q3, WHY, "Archive", None), "Possible: Jonas Feld"),
    (controls.submit, (JONAS, ACCESS_Q3, WHY, None, None), "add a file, or say where"),
    (controls.submit, (JONAS, ACCESS_Q3, WHY, None, ("x.exe", b"MZ")), "ends with"),
    (controls.review, (SOFIA, SAMPLE_47, "accepted", WHY, D(2027, 1, 1)), "may not decide on this evidence"),
    (controls.review, (TOBIAS, SAMPLE_47, "accepted", WHY, D(2027, 1, 1)), "may not decide on this evidence"),
    (controls.review, (AMARA, SAMPLE_47, "accepted", WHY, None), "until when it counts"),
    (controls.review, (AMARA, SAMPLE_47, "accepted", WHY, D(2026, 11, 30)), "until when it counts"),
    (controls.review, (AMARA, SAMPLE_47, "accepted", WHY, D(2031, 1, 1)), "until when it counts"),
    (controls.review, (AMARA, SAMPLE_47, "rejected", WHY, D(2027, 1, 1)), "only accepted evidence"),
    (controls.review, (AMARA, SAMPLE_47, "expired", WHY, None), "accepted, incomplete or rejected"),
    (controls.ask, (AMARA, EYES, "evidence:x", "x", "x", *NOV, D(2026, 11, 30), KATYA, WHY), "in the past"),
    (controls.ask, (AMARA, EYES, "evidence:x", "x", "x", D(2027, 1, 1), D(2027, 2, 1), TODAY, KATYA, WHY), "not started"),
    (controls.start, (SOFIA, LIMITS, WHY), "may not put this control"),
    (controls.retire, (KATYA, EYES, WHY), "may not retire"),
    (controls.repair, (AMARA, "issue:incomplete-access-review", WHY), "Possible: Jonas Feld"),
    (controls.repair, (SOFIA, "issue:agent-test-rights", WHY), "not about a control"),
])  # fmt: skip
def test_steps_that_are_refused(unchanged, step, args, text):
    with pytest.raises(Refused, match=text):
        do(unchanged, step, *args)


def test_steps_at_the_wrong_moment(unchanged):
    for step, args in [
        (controls.submit, (KATYA, RECORDS, WHY, "Archive", None)),
        (controls.review, (AMARA, ACCESS_Q3, "accepted", WHY, D(2027, 1, 1))),
        (controls.take, (AMARA, ACCESS_Q3, WHY)),
        (controls.start, (AMARA, EYES, WHY)),
        (controls.record_test, (TOBIAS, SAMPLING, "design", "inspection", plan())),
    ]:  # fmt: skip
        with pytest.raises(store.Conflict):
            do(unchanged, step, *args)


def test_what_was_handed_in_cannot_be_rewritten_in_the_register(unchanged):
    """Otherwise somebody could stretch the period of accepted evidence, or how long it counts."""
    r, _ = look(unchanged)
    for id in (RECORDS, SAMPLE_47):
        for values in ({"period_start": "2026-01-01"}, {"description": "Everything"}, {"due": "2027-01-01"}):
            with pytest.raises(Refused, match="stays as it is"):
                do(unchanged, store.change, id, r.records[id].version, values, WHY)
    for values in ({"valid_until": "2030-01-01"}, {"remark": "Fine"}):
        with pytest.raises(Refused, match="result of a decision|decision"):
            do(unchanged, store.change, ACCESS_Q3, r.records[ACCESS_Q3].version, values, WHY)


def test_only_a_confirmed_deficiency_becomes_an_issue_and_only_once(bank):
    r, _ = look(bank)
    good, waiting = rules.latest(r, EYES, "operation").id, rules.waiting(r, SAMPLING, "design").id
    rest = ("Name", "Text", "low", SOFIA, TODAY, WHY)
    for id in (good, waiting):
        with pytest.raises(Refused, match="only a confirmed test that found"):
            do(bank, controls.raise_issue, AMARA, id, *rest)
    failed = rules.latest(r, PROOF, "operation").id
    do(bank, controls.raise_issue, AMARA, failed, *rest)
    with pytest.raises(store.Conflict, match="already raised"):
        do(bank, controls.raise_issue, AMARA, failed, *rest)


def test_the_tester_cannot_confirm(bank):
    id = do(bank, controls.record_test, JONAS, EYES, "operation", "inspection", work(*NOV, 31, 31, evidence=[RECORDS]))
    with pytest.raises(Refused, match="Possible: Amara Diallo"):
        do(bank, controls.confirm, JONAS, id, True, WHY)
    with pytest.raises(Refused, match="Possible: Amara Diallo"):  # the owner of the control neither
        do(bank, controls.confirm, KATYA, id, True, WHY)


@pytest.mark.parametrize("values", [
    {"decided_by": JONAS, "confirmed": True, "decision_reason": "x", "decided_on": TODAY},  # confirms the own test
    {"confirmed": True}, {"population": 3}, {"passed": -1}, {"passed": 0}, {"period_end": None}, {"period_end": D(2027, 1, 1)},
    {"aspect": "design"}, {"aspect": "effective"}, {"way": "guess"}, {"org": "other-bank"},
])  # fmt: skip
def test_the_database_itself_refuses_bad_tests(unchanged, values):
    row = {"org": ID, "control": EYES, "aspect": "operation", "way": "inspection", "procedure": "x", "finding": "x",
           "answers": {}, "described": {}, "period_start": NOV[0], "period_end": NOV[1], "population": 31,
           "passed": 31, "failed": 0, "unknown": 0,
           "needed": 25, "person": JONAS, "day": TODAY}  # fmt: skip
    with pytest.raises(sa.exc.IntegrityError), unchanged.begin() as conn:
        conn.execute(sa.insert(t.tests).values(**{**row, **values}))


@pytest.mark.parametrize("values", [
    {"decided_by": KATYA, "outcome": "accepted", "remark": "x", "decided_on": TODAY}, {"reference": None},
    {"outcome": "accepted"},
    {"file": b"x"}, {"decided_by": AMARA, "outcome": "fine", "remark": "x", "decided_on": TODAY},
])  # fmt: skip
def test_the_database_itself_refuses_bad_submissions(unchanged, values):
    row = {"org": ID, "evidence": RECORDS, "content": "x", "reference": "Archive", "person": KATYA, "day": TODAY}
    with pytest.raises(sa.exc.IntegrityError), unchanged.begin() as conn:
        conn.execute(sa.insert(t.submissions).values(**{**row, **values}))


def test_two_people_cannot_both_decide(bank):
    test = rules.waiting(look(bank)[0], SAMPLING, "design").id
    for step, calls in [
        (controls.confirm, [(AMARA, test, True, WHY), (AMARA, test, False, WHY)]),
        (controls.review, [(AMARA, SAMPLE_47, "accepted", WHY, D(2027, 1, 1)), (JONAS, SAMPLE_47, "rejected", WHY, None)]),
    ]:  # fmt: skip

        def attempt(args, step=step):
            try:
                do(bank, step, *args)
                return "done"
            except store.Conflict:
                return "too late"

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(attempt, calls)) == ["done", "too late"]


def test_a_bank_from_before_controls_were_tested_is_completed_once(db):
    with db.begin() as conn:
        seed_bank(conn)
        for table in (t.test_evidence, t.tests, t.submissions):
            conn.execute(sa.delete(table))
        d = store.t.details["control"]
        conn.execute(sa.update(d).values(scope=None, testing=None, category=None))
        conn.execute(sa.update(d).where(d.c.id == EYES).values(scope="Written by somebody"))
    assert any("11 control tests" in line for line in add_bank(db))
    r, _ = look(db)
    assert r.records[EYES]["scope"] == "Written by somebody" and r.records[PROOF]["scope"]
    assert not add_bank(db)


def test_another_organisation_is_untouched(bank):
    with bank.begin() as conn:
        conn.execute(sa.insert(store.t.organisations).values(id="other-bank", name="Other", about="x"))
        r, book = store.load(conn, "other-bank"), controls.load_controls(conn, "other-bank")
        assert not r.tests and not book.submissions
        with pytest.raises(store.Unknown):
            controls.file_of(conn, "other-bank", 1)
