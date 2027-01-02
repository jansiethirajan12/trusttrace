"""What the rules find at Halden Bank. The list is written by hand, so a rule that stops working is noticed."""

from datetime import timedelta

import pytest
import sqlalchemy as sa
from sqlalchemy.pool import StaticPool

from trusttrace.db.engine import migrate
from trusttrace.governance import store
from trusttrace.governance.access.store import load_book
from trusttrace.governance.bank import ID, seed_bank
from trusttrace.governance.risk.method import rate
from trusttrace.governance.risk.rules import (
    advice,
    closers,
    closing_obstacles,
    concerns,
    confirmers,
    escalated,
    reach,
    risk_questions,
    today,
    working_controls,
)
from trusttrace.governance.risk.store import load_risks

AGENT, CLOUD, DATA = "risk:agent-excess-access", "risk:cloud-concentration", "risk:customer-data-disclosure"
DORMANT, MESSAGES, ADMINS, RELEASE = (
    "risk:dormant-accounts", "risk:messaging-outage", "risk:privileged-misuse", "risk:release-error")
PLANTED = {
    ("no-treatment", "contradiction", AGENT), ("no-treatment", "contradiction", DATA),
    ("rating-out-of-date", "overdue", DATA), ("rating-out-of-date", "overdue", MESSAGES),
    ("acceptance-expired", "overdue", MESSAGES), ("action-overdue", "overdue", ADMINS),
    ("assessment-waiting", "missing", CLOUD), ("not-assessed", "missing", DORMANT),
}


@pytest.fixture(scope="module")
def bank():
    engine = sa.create_engine("sqlite://", poolclass=StaticPool)
    migrate(engine)
    with engine.begin() as conn:
        seed_bank(conn)
        return store.load(conn, ID), load_risks(conn, ID), load_book(conn, ID)


def test_the_rules_find_exactly_what_was_planted(bank):
    r, book, _ = bank
    found = [(q.rule, q.nature, q.record) for q in risk_questions(r, book)]
    assert set(found) == PLANTED and len(found) == len(PLANTED)
    assert all(q.why and q.next for q in risk_questions(r, book))


def test_stored_ratings_follow_from_their_own_method(bank):
    _, book, _ = bank
    for a in book.assessments:
        again = rate(book.methods[a.method], a.likelihood, a.impacts, list(a.controls))
        assert (a.inherent, a.residual, a.why) == (again.inherent, again.residual, again.why)


def test_lost_evidence_changes_what_today_would_give_but_not_the_confirmed_rating(bank):
    r, book, _ = bank
    a = book.current(DATA)
    now = today(r, book, a)
    assert a.residual == "moderate" and now.rating.residual == "high"
    assert [next(w for w in ("no longer counts", "has not been judged", "version 2 applies", "180 days") if w in x)
            for x in now.outdated] == ["no longer counts", "has not been judged", "version 2 applies", "180 days"]


def test_what_waits_too_long_is_escalated_after_the_days_of_the_method(bank):
    r, book, _ = bank
    assert {x.id for x in r.of("risk") if escalated(r, book, x.id)} == {AGENT, DATA}
    said = {q.record: q.next for q in risk_questions(r, book) if q.rule in ("no-treatment", "acceptance-expired")}
    assert "19 days have passed, and the method allows 14" in said[AGENT]
    assert f"by {r.today + timedelta(days=3)}" in said[MESSAGES]


def test_only_an_untroubled_risk_can_be_closed(bank):
    r, book, _ = bank
    assert [x.id for x in r.of("risk") if not closing_obstacles(r, book, x.id)] == [RELEASE]
    assert any("still rated high" in x for x in closing_obstacles(r, book, MESSAGES))  # having been accepted does not help


def test_a_planned_control_lowers_nothing_and_advice_says_what_it_could_do(bank):
    r, book, access = bank
    assert [c.id for c in working_controls(r, AGENT)] == ["control:conversation-sampling"]
    found = advice(r, book, access, AGENT)
    assert any("into operation" in x.what and x.would_give == "moderate" for x in found)
    assert any("Customer Assist agent: Remove one half" in x.what and x.would_give is None for x in found)


def test_an_access_concern_names_the_risk_that_already_covers_it(bank):
    r, _, access = bank
    about = {(c.question.rule, c.question.record): c.risks for c in concerns(r, access)}
    assert about["duties-in-one-hand", "agent:customer-assist"] == (AGENT,)
    assert about["access-after-leaving", "human:nora-aziz"] == ()


def test_business_impact_is_followed_to_the_services(bank):
    r, _, _ = bank
    found = {x.id: (names, certain) for x, names, certain in reach(r, AGENT)}
    assert found["service:customer-support"] == (("Customer Profile", "Customer support"), True)
    assert "service:customer-payments" in found


def test_people_who_decide_are_not_those_who_did_the_work(bank):
    r, book, _ = bank
    assert confirmers(r, book.method, book.waiting(CLOUD)) == ["human:amara-diallo", "human:jonas-feld"]
    assert closers(r, book, ADMINS) == ["human:amara-diallo"]  # Jonas rated it and has an action
