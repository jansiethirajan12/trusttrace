"""The life of a risk against a real database, on SQLite and PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import date, timedelta

import pytest
import sqlalchemy as sa
from conftest import needs_postgres
from dbtools import empty_database

from trusttrace.db.engine import migrate
from trusttrace.governance import store
from trusttrace.governance.access import store as access
from trusttrace.governance.bank import ID, TODAY, seed_bank
from trusttrace.governance.model import Refused
from trusttrace.governance.risk import store as risks
from trusttrace.governance.risk import tables as t
from trusttrace.governance.risk.method import EXAMPLE
from trusttrace.governance.risk.rules import closing_obstacles, concerns, risk_questions, today
from trusttrace.manage import add_bank

WHY = "because of a test"
SOFIA, AMARA, JONAS, HENRIK = "human:sofia-lind", "human:amara-diallo", "human:jonas-feld", "human:henrik-solberg"
KATYA, TOBIAS, NORA = "human:katya-moreno", "human:tobias-renner", "human:nora-aziz"
AGENT, CLOUD, DATA = "risk:agent-excess-access", "risk:cloud-concentration", "risk:customer-data-disclosure"
DORMANT, MESSAGES, ADMINS, RELEASE = (
    "risk:dormant-accounts", "risk:messaging-outage", "risk:privileged-misuse", "risk:release-error")
SAMPLING, REVIEW, EYES = "control:conversation-sampling", "control:privileged-access-review", "control:four-eyes-release"
SOON = TODAY + timedelta(days=30)
PLAN = [("Take the test rights away", SOFIA, SOON)]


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
        return store.load(conn, ID), risks.load_risks(conn, ID)


def status(bank, risk):
    r, _ = look(bank)
    return r.records[risk].state(r.today)


def judge(likelihood=4, impact=4, **controls):
    return risks.Judgement("Somebody steers the agent", likelihood, WHY, dict.fromkeys(EXAMPLE["areas"], impact), WHY,
                           {f"control:{k.replace('_', '-')}": v for k, v in controls.items()})


UNSHOWN = ("not-shown", "")


def rated(bank, risk, by, other, j):
    id = do(bank, risks.assess, by, risk, j)
    do(bank, risks.confirm, other, id, True, WHY)
    return id


# --- the whole way, as in the brief ----------------------------------------


def test_an_agent_with_too_much_access_from_the_finding_to_the_closed_risk(bank):
    with bank.connect() as conn:  # 1 a concern is found, 2 it leads to applications, and a risk already speaks of it
        r, book, rights = store.load(conn, ID), risks.load_risks(conn, ID), access.load_book(conn, ID)
    assert any(c.question.record == "agent:customer-assist" and c.risks == (AGENT,) for c in concerns(r, rights))
    assert book.current(AGENT).residual == "high"  # 6 to 8 inherent, controls, residual: nothing is shown to work
    id = do(bank, risks.propose, TOBIAS, AGENT, "reduce", "Take back what it does not need", actions=PLAN)  # 10 treatment
    do(bank, risks.decide, SOFIA, id, True, WHY)
    assert status(bank, AGENT) == "in-treatment"
    lent = next(d.id for d in rights.passed if d.permission == "app:payments-hub#release-payment")
    action = look(bank)[1].treatment(AGENT).actions[0].id
    do(bank, access.take_back, JONAS, lent, "The agent must not release payments")
    do(bank, risks.finish, SOFIA, action, "The right was taken back")  # 11 remediation
    r, book = look(bank)
    assert not any(c.question.record == "agent:customer-assist" for c in concerns(r, load_rights(bank)))
    assert book.current(AGENT).residual == "high"  # finished work changes no rating
    assert "reduction-not-shown" in {q.rule for q in risk_questions(r, book) if q.record == AGENT}
    with pytest.raises(Refused, match="still rated high.*not been assessed again"):
        do(bank, risks.close, AMARA, AGENT, WHY)
    rated(bank, AGENT, JONAS, AMARA, judge(2, 4, conversation_sampling=UNSHOWN))  # 12 has it really become smaller?
    r, book = look(bank)
    assert book.current(AGENT).residual == "moderate" and not closing_obstacles(r, book, AGENT)
    do(bank, risks.close, AMARA, AGENT, "Shown to be within the limit")
    assert status(bank, AGENT) == "closed" and look(bank)[1].treatment(AGENT) is None
    with bank.connect() as conn:
        steps = [h["action"] for h in store.history(conn, ID, AGENT)]
    wanted = {"treatment proposed", "treatment agreed", "action done", "risk assessed", "rating confirmed", "risk closed"}
    assert wanted <= set(steps)


def load_rights(bank):
    with bank.connect() as conn:
        return access.load_book(conn, ID)


# --- rating -----------------------------------------------------------------


def test_a_rating_counts_only_after_a_second_person_confirmed_it(bank):
    id = do(bank, risks.assess, HENRIK, DORMANT, judge(2, 2, privileged_access_review=UNSHOWN))
    assert look(bank)[1].current(DORMANT) is None and status(bank, DORMANT) == "identified"
    with pytest.raises(Refused, match="Possible: Amara Diallo, Jonas Feld"):
        do(bank, risks.confirm, HENRIK, id, True, WHY)
    do(bank, risks.confirm, JONAS, id, True, WHY)
    assert look(bank)[1].current(DORMANT).residual == "low" and status(bank, DORMANT) == "assessed"
    with pytest.raises(store.Conflict, match="already decided"):
        do(bank, risks.confirm, AMARA, id, True, WHY)


def test_a_rejected_rating_stays_on_record_and_changes_nothing(bank):
    before = look(bank)[1].current(RELEASE)
    id = do(bank, risks.assess, TOBIAS, RELEASE, judge(5, 5, release_approval=UNSHOWN))
    do(bank, risks.confirm, KATYA, id, False, "Far too dark")
    _, book = look(bank)
    assert book.current(RELEASE) == before and book.assessments[-1].confirmed is False and book.waiting(RELEASE) is None


@pytest.mark.parametrize(("risk", "j", "says"), [
    (AGENT, judge(conversation_sampling=("effective", "I think so")), "no accepted evidence counts today"),
    (DATA, judge(conversation_sampling=UNSHOWN, supplier_assurance=("partly", "It was fine")), "no accepted evidence"),
    (AGENT, judge(), "say something about each control"),
    (AGENT, judge(conversation_sampling=UNSHOWN, agent_tool_limits=UNSHOWN), "each control in operation"),  # only planned
    (RELEASE, judge(release_approval=("effective", " ")), "say why"),
    (AGENT, judge(conversation_sampling=("failed", "I think so")), "cannot be called 'failed'"),
    (AGENT, judge(6, conversation_sampling=UNSHOWN), "from 1 to 5"), (AGENT, judge(0, conversation_sampling=UNSHOWN), "1 to 5"),
    (AGENT, judge(impact=9, conversation_sampling=UNSHOWN), "from 1 to 5"),
    (CLOUD, judge(), "already waits"),
])
def test_ratings_that_are_refused(unchanged, risk, j, says):
    with pytest.raises((Refused, store.Conflict), match=says):
        do(unchanged, risks.assess, JONAS, risk, j)


def test_people_who_left_and_agents_cannot_act(unchanged):
    for who in (NORA, "agent:customer-assist", "human:nobody"):
        with pytest.raises(Refused, match="active employee"):
            do(unchanged, risks.assess, who, AGENT, judge(conversation_sampling=UNSHOWN))


# --- the method ------------------------------------------------------------


def test_a_new_method_changes_no_old_rating_and_marks_it_as_out_of_date(bank):
    before = look(bank)[1].current(RELEASE)
    body = {**deepcopy(EXAMPLE), "lowers": {"effective": 0, "partly": 0}}
    assert do(bank, risks.set_method, 2, body, "Controls counted for too much") == 3
    r, book = look(bank)
    assert book.current(RELEASE) == before  # same rating, same explanation, same version
    now = today(r, book, before)
    assert any("version 2" in x and "version 3 applies" in x for x in now.outdated) and now.rating.residual == "high" != (
        before.residual)
    with pytest.raises(store.Conflict, match="newer version"):
        do(bank, risks.set_method, 2, body, WHY)
    with pytest.raises(Refused, match="nothing would change"):
        do(bank, risks.set_method, 3, body, WHY)


def test_other_scales_cannot_be_recalculated_without_a_person(bank):
    body = deepcopy(EXAMPLE)
    body["likelihood"][0]["meaning"] = "Less than once in a hundred years"
    do(bank, risks.set_method, 2, body, WHY)
    r, book = look(bank)
    assert today(r, book, book.current(RELEASE)).rating is None


def test_a_rating_made_before_a_new_method_cannot_be_confirmed(bank):
    do(bank, risks.set_method, 2, {**deepcopy(EXAMPLE), "most": 2}, WHY)
    waiting = look(bank)[1].waiting(CLOUD).id
    with pytest.raises(Refused, match="out of date.*version 3 applies"):
        do(bank, risks.confirm, AMARA, waiting, True, WHY)
    do(bank, risks.confirm, AMARA, waiting, False, "Please use the new method")


def test_the_database_refuses_to_rewrite_a_method(bank):
    for change in (sa.update(t.methods).values(reason="nicer"), sa.delete(t.methods).where(t.methods.c.version == 2)):
        with pytest.raises(sa.exc.DBAPIError, match="append-only"), bank.begin() as conn:
            conn.execute(change)


# --- accepting --------------------------------------------------------------


def test_acceptance_without_authority_is_refused_and_an_accepted_risk_keeps_its_rating(bank):
    """Gap G-RSK-03."""
    id = do(bank, risks.propose, SOFIA, AGENT, "accept", "Until the limits arrive", until=SOON)
    for who in (HENRIK, JONAS):  # not the owner, and not even security: this rating is for Technology Risk alone
        with pytest.raises(Refused, match="may not decide to accept a risk rated high. Possible: Amara Diallo"):
            do(bank, risks.decide, who, id, True, WHY)
    do(bank, risks.decide, AMARA, id, True, "Until then only")
    r, book = look(bank)
    assert status(bank, AGENT) == "accepted" and r.records[AGENT]["accepted_until"] == SOON
    assert book.current(AGENT).residual == "high" and AGENT in {x.id for x in r.of("risk") if x.status != "closed"}
    with pytest.raises(Refused, match="still rated high"):
        do(bank, risks.close, AMARA, AGENT, WHY)
    with bank.begin() as conn:  # the days pass, and nobody does anything
        conn.execute(sa.update(store.t.organisations).values(frozen_on=SOON + timedelta(days=1)))
    assert status(bank, AGENT) == "acceptance-expired"
    assert "acceptance-expired" in {q.rule for q in risk_questions(*look(bank)) if q.record == AGENT}


@pytest.mark.parametrize(("who", "risk", "kind", "more", "says"), [
    (SOFIA, AGENT, "accept", {"until": TODAY + timedelta(days=61)}, "60 days at most"), (SOFIA, AGENT, "accept", {}, "60 days"),
    (SOFIA, AGENT, "accept", {"until": TODAY}, "60 days"),
    (SOFIA, AGENT, "accept", {"until": SOON, "actions": PLAN}, "not a plan"),
    (KATYA, RELEASE, "accept", {"until": SOON}, "within the limit"),
    (SOFIA, MESSAGES, "accept", {"until": SOON}, "assess it again"),
    (JONAS, DORMANT, "reduce", {"actions": PLAN}, "confirmed rating"), (SOFIA, AGENT, "reduce", {}, "by whom and until when"),
    (SOFIA, AGENT, "ignore", {"actions": PLAN}, "one of"),
    (SOFIA, AGENT, "reduce", {"until": SOON, "actions": PLAN}, "what will be"),
    (SOFIA, AGENT, "reduce", {"actions": [("x", NORA, SOON)]}, "active employee"),
    (SOFIA, AGENT, "reduce", {"actions": [("x", SOFIA, date(2026, 11, 30))]}, "in the past"),
    (SOFIA, AGENT, "reduce", {"actions": [("x", "human:nobody", SOON)]}, "no person called"),
])
def test_treatments_that_are_refused(unchanged, who, risk, kind, more, says):
    with pytest.raises(Refused, match=says):
        do(unchanged, risks.propose, who, risk, kind, WHY, **more)


def test_nobody_may_accept_a_critical_risk(bank):
    rated(bank, AGENT, JONAS, AMARA, judge(5, 5, conversation_sampling=UNSHOWN))
    with pytest.raises(Refused, match="nobody may accept a risk rated critical"):
        do(bank, risks.propose, SOFIA, AGENT, "accept", WHY, until=SOON)


def test_an_acceptance_ends_when_the_risk_turns_out_to_be_bigger(bank):
    id = do(bank, risks.propose, SOFIA, AGENT, "accept", WHY, until=SOON)
    do(bank, risks.decide, AMARA, id, True, WHY)
    rated(bank, AGENT, JONAS, AMARA, judge(5, 5, conversation_sampling=UNSHOWN))
    r, book = look(bank)
    assert book.treatment(AGENT) is None and status(bank, AGENT) == "assessed" and r.records[AGENT]["accepted_until"] is None
    assert "no-treatment" in {q.rule for q in risk_questions(r, book) if q.record == AGENT}


def test_an_acceptance_lasts_through_an_equal_rating(bank):
    id = do(bank, risks.propose, SOFIA, AGENT, "accept", WHY, until=SOON)
    do(bank, risks.decide, AMARA, id, True, WHY)
    rated(bank, AGENT, JONAS, AMARA, judge(4, 4, conversation_sampling=UNSHOWN))
    assert status(bank, AGENT) == "accepted"


# --- plans and work ---------------------------------------------------------


def test_an_agreed_plan_applies_until_another_one_is_agreed(bank):
    old = look(bank)[1].treatment(ADMINS)
    id = do(bank, risks.propose, HENRIK, ADMINS, "avoid", "Switch direct access off", actions=[("Switch it off", HENRIK, SOON)])
    assert look(bank)[1].treatment(ADMINS).id == old.id and status(bank, ADMINS) == "in-treatment"
    with pytest.raises(Refused, match="may not decide"):
        do(bank, risks.decide, HENRIK, id, True, WHY)  # his own proposal
    do(bank, risks.decide, AMARA, id, True, WHY)
    _, book = look(bank)
    assert book.treatment(ADMINS).id == id
    assert next(x for x in book.treatments if x.id == old.id).ended_because == "Replaced by a newer decision"


def test_a_refused_proposal_leaves_everything_as_it_was(bank):
    id = do(bank, risks.propose, HENRIK, ADMINS, "avoid", WHY, actions=PLAN)
    with pytest.raises(store.Conflict, match="another proposal"):
        do(bank, risks.propose, JONAS, ADMINS, "avoid", WHY, actions=PLAN)
    do(bank, risks.decide, AMARA, id, False, WHY)
    assert look(bank)[1].proposal(ADMINS) is None and status(bank, ADMINS) == "in-treatment"


def test_only_the_named_person_or_an_overseer_says_that_work_is_done(bank):
    action = look(bank)[1].treatment(ADMINS).actions[1]
    with pytest.raises(Refused, match="may not say that this is done"):
        do(bank, risks.finish, KATYA, action.id, WHY)
    with pytest.raises(Refused, match="no evidence called"):
        do(bank, risks.finish, action.owner, action.id, WHY, "risk:dormant-accounts")
    do(bank, risks.finish, action.owner, action.id, WHY, "evidence:release-records-nov")
    with pytest.raises(store.Conflict, match="already done"):
        do(bank, risks.finish, action.owner, action.id, WHY)


def test_closing_needs_somebody_independent(bank):
    with pytest.raises(Refused, match="Katya Moreno may not close"):
        do(bank, risks.close, KATYA, RELEASE, WHY)
    do(bank, risks.close, AMARA, RELEASE, WHY)
    with pytest.raises(Refused, match="already closed"):
        do(bank, risks.close, AMARA, RELEASE, WHY)


def test_a_closed_risk_opens_again_only_with_a_confirmed_new_rating(bank):
    do(bank, risks.close, AMARA, RELEASE, WHY)
    with pytest.raises(Refused, match="only an open risk"):
        do(bank, risks.propose, KATYA, RELEASE, "reduce", WHY, actions=PLAN)
    id = do(bank, risks.assess, TOBIAS, RELEASE, judge(5, 5, release_approval=UNSHOWN))
    assert status(bank, RELEASE) == "closed"
    assert {q.rule for q in risk_questions(*look(bank)) if q.record == RELEASE} == {"assessment-waiting"}
    do(bank, risks.confirm, AMARA, id, True, "An update has gone wrong")
    assert status(bank, RELEASE) == "assessed" and look(bank)[1].current(RELEASE).residual == "critical"


# --- new risks --------------------------------------------------------------

NEW = {"category": "identity-and-access", "cause": "a", "event": "b", "impact": "c", "source": "Access governance"}


def test_a_new_risk_is_connected_and_owned_from_the_start(bank):
    do(bank, risks.identify, JONAS, "risk:old-rights", "Rights after leaving", NEW, [NORA, "app:report-archive"], HENRIK, WHY)
    r, _ = look(bank)
    assert {x.id for x in r.linked("risk:old-rights", "affects")} == {NORA, "app:report-archive"}
    assert r.owner("risk:old-rights", "risk") == HENRIK and status(bank, "risk:old-rights") == "identified"


def test_a_risk_that_cannot_be_registered_leaves_no_trace(bank):
    nothing, wrong, left = ([], HENRIK, "would affect"), ([SAMPLING], HENRIK, "cannot connect"), ([NORA], NORA, "active")
    for affects, owner, says in (nothing, wrong, left):
        with pytest.raises(Refused, match=says):
            do(bank, risks.identify, JONAS, "risk:half", "Half", NEW, affects, owner, WHY)
    assert "risk:half" not in look(bank)[0].records


# --- the database, and two people at once -----------------------------------


@pytest.mark.parametrize("values", [
    {"decided_by": JONAS, "confirmed": True, "decision_reason": "x", "decided_on": TODAY, "person": JONAS},
    {"decided_by": AMARA, "confirmed": None, "decision_reason": "x", "decided_on": TODAY}, {"method": 9}, {"risk": EYES},
])
def test_the_database_itself_refuses_bad_assessments(unchanged, values):
    with pytest.raises(sa.exc.IntegrityError), unchanged.begin() as conn:
        row = dict(conn.execute(sa.select(t.assessments).limit(1)).mappings().one())
        conn.execute(sa.insert(t.assessments).values(**{**row, "id": 900, **values}))


@pytest.mark.parametrize("values", [
    {"kind": "accept", "until": None}, {"kind": "reduce", "until": SOON}, {"kind": "hope", "until": None},
    {"risk": AGENT}, {"proposed_by": AMARA}, {"ended_on": None},
])
def test_the_database_itself_refuses_bad_treatments(unchanged, values):
    with pytest.raises(sa.exc.IntegrityError), unchanged.begin() as conn:
        row = dict(conn.execute(sa.select(t.treatments).where(t.treatments.c.kind == "accept")).mappings().one())
        conn.execute(sa.insert(t.treatments).values(**{**row, "id": 900, "ended_on": TODAY, "ended_because": "x", **values}))


def test_two_people_cannot_both_decide(bank):
    id = look(bank)[1].waiting(CLOUD).id

    def decide(who_and_answer):
        try:
            do(bank, risks.confirm, who_and_answer[0], id, who_and_answer[1], WHY)
            return True
        except store.Conflict:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(decide, [(AMARA, True), (JONAS, False)])) == [False, True]


def test_a_bank_from_before_risks_were_rated_is_completed_once(db):
    with db.begin() as conn:
        seed_bank(conn)
        if db.dialect.name == "sqlite":
            conn.execute(sa.text("DROP TRIGGER gov_risk_methods_delete"))
        else:
            conn.execute(sa.text("ALTER TABLE gov_risk_methods DISABLE TRIGGER gov_risk_methods_rows"))
        for table in reversed(t.TABLES):
            conn.execute(sa.delete(table))
    assert ["7 risk assessments" in x for x in add_bank(db)] == [True] and add_bank(db) == []


def test_another_organisation_is_untouched(bank):
    with bank.begin() as conn:
        conn.execute(sa.insert(store.t.organisations).values(id="other", name="Other", about="x"))
        with pytest.raises(store.Unknown):
            risks.confirm(conn, "other", "sam", AMARA, 1, True, WHY)
        assert risks.load_risks(conn, "other").method is None
