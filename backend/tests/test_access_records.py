"""Access processes against a real database, on SQLite and PostgreSQL: asking, deciding, moving, leaving, joining, reviewing."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa
from conftest import needs_postgres
from dbtools import empty_database

from trusttrace.db.engine import migrate
from trusttrace.db.tables import users
from trusttrace.governance import store
from trusttrace.governance.access import store as access
from trusttrace.governance.access import tables as t
from trusttrace.governance.access.lifecycle import plan_change
from trusttrace.governance.access.rules import effective
from trusttrace.governance.bank import ID, TODAY, seed_bank
from trusttrace.governance.model import Refused
from trusttrace.manage import add_bank, main

WHY = "because of a test"
PRIYA, KATYA, HENRIK, ELIN = "human:priya-nair", "human:katya-moreno", "human:henrik-solberg", "human:elin-sandvik"
JONAS, AMARA, SOFIA, MAREK = "human:jonas-feld", "human:amara-diallo", "human:sofia-lind", "human:marek-dvorak"
AGENT = "agent:customer-assist"
CREATE, CORRECT = "app:payments-hub#create-payment", "app:core-ledger#correct-booking"
ADMIN, PLATFORM = "app:payments-hub#administer", "role:platform-operations"
WAITING = 2  # the planted request: Henrik wants to administer the Payments Hub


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
        return store.load(conn, ID), access.load_book(conn, ID)


def can(bank, who) -> set[str]:
    return set(effective(*look(bank)).get(who, {}))


def one(rows, id):
    return next(x for x in rows if x.id == id)


def actions(bank, who) -> list[str]:
    with bank.connect() as conn:
        return [h["action"] for h in store.history(conn, ID, who)]


# --- asking and deciding ---------------------------------------------------


def test_access_starts_only_after_both_approvals(bank):
    do(bank, access.decide, KATYA, WAITING, True, WHY)
    assert ADMIN not in can(bank, HENRIK) and one(look(bank)[1].requests, WAITING).status == "open"
    do(bank, access.decide, JONAS, WAITING, True, WHY)
    _, book = look(bank)
    given = next(a for a in book.access if a.request == WAITING)
    assert ADMIN in can(bank, HENRIK) and one(book.requests, WAITING).status == "approved"
    assert (given.approved_by, given.until, given.since) == (KATYA, date(2026, 12, 15), TODAY)
    assert {"request approved", "access given"} <= set(actions(bank, HENRIK))


def test_one_refusal_ends_the_request(bank):
    do(bank, access.decide, JONAS, WAITING, False, WHY)
    assert one(look(bank)[1].requests, WAITING).status == "rejected" and ADMIN not in can(bank, HENRIK)
    with pytest.raises(store.Conflict):
        do(bank, access.decide, KATYA, WAITING, True, WHY)


@pytest.mark.parametrize("person", [HENRIK, SOFIA, PRIYA, AGENT, "human:nora-aziz", "human:nobody"])
def test_who_may_not_decide(unchanged, person):
    with pytest.raises(Refused):
        do(unchanged, access.decide, person, WAITING, True, WHY)


def test_whoever_asked_for_somebody_else_does_not_decide_either(bank):
    id = do(bank, access.ask, KATYA, SOFIA, WHY, permission=CREATE)
    with pytest.raises(Refused, match="their own request"):
        do(bank, access.decide, KATYA, id, True, WHY)
    do(bank, access.decide, ELIN, id, True, WHY)
    assert CREATE in can(bank, SOFIA)


@pytest.mark.parametrize("person", [HENRIK, KATYA])
def test_the_database_itself_refuses_self_approval(unchanged, person):
    """Even if the code above were wrong. Katya never asked for it, so a forged name is refused by the key instead."""
    row = {"org": ID, "request": WAITING, "identity": HENRIK if person == HENRIK else PRIYA, "requested_by": HENRIK,
           "step": "owner", "person": person, "approve": True, "reason": WHY, "day": TODAY}
    with pytest.raises(sa.exc.IntegrityError), unchanged.begin() as conn:
        conn.execute(sa.insert(t.decisions).values(**row))


def test_decisions_cannot_be_rewritten(bank):
    do(bank, access.decide, KATYA, WAITING, True, WHY)
    for change in (sa.update(t.decisions).values(approve=False), sa.delete(t.decisions)):
        with pytest.raises(sa.exc.DBAPIError), bank.begin() as conn:
            conn.execute(change)


@pytest.mark.parametrize("more", [
    {"permission": ADMIN}, {"permission": ADMIN, "basis": "temporary"},
    {"permission": ADMIN, "basis": "temporary", "until": TODAY},
    {"permission": ADMIN, "basis": "temporary", "until": date(2027, 6, 1)},
    {"permission": CREATE, "until": date(2026, 12, 9)}, {"role": PLATFORM}, {},
    {"role": PLATFORM, "permission": ADMIN},
    {"permission": "app:payments-hub#nothing"}, {"role": PLATFORM, "basis": "emergency"},
    {"permission": CREATE, "basis": "forever"}])
def test_requests_that_are_refused(unchanged, more):
    with pytest.raises(Refused):
        do(unchanged, access.ask, SOFIA, SOFIA, WHY, **more)


def test_the_same_thing_is_not_asked_for_twice(bank):
    with pytest.raises(Refused, match="already has"):
        do(bank, access.ask, PRIYA, PRIYA, WHY, role="role:payment-operations")
    do(bank, access.ask, SOFIA, SOFIA, WHY, permission=CREATE)
    with pytest.raises(store.Conflict):
        do(bank, access.ask, KATYA, SOFIA, WHY, permission=CREATE)


def test_only_the_person_who_asked_withdraws(bank):
    with pytest.raises(Refused):
        do(bank, access.withdraw, KATYA, WAITING, WHY)
    do(bank, access.withdraw, HENRIK, WAITING, WHY)
    assert one(look(bank)[1].requests, WAITING).status == "withdrawn"


def test_temporary_access_ends_without_anybody_doing_anything(bank):
    do(bank, access.decide, KATYA, WAITING, True, WHY)
    do(bank, access.decide, JONAS, WAITING, True, WHY)
    r, book = look(bank)
    assert ADMIN in effective(r, book, date(2026, 12, 14))[HENRIK]
    assert ADMIN not in effective(r, book, date(2026, 12, 15))[HENRIK]


def test_emergency_access_starts_at_once_and_is_judged_afterwards(bank):
    id = do(bank, access.ask, MAREK, MAREK, WHY, permission=CORRECT, basis="emergency")
    r, book = look(bank)
    given = next(a for a in book.access if a.request == id)
    assert CORRECT in can(bank, MAREK) and (given.until - given.since).days == 1 and given.approved_by is None
    with pytest.raises(Refused, match="already used"):
        do(bank, access.withdraw, MAREK, id, WHY)
    do(bank, access.decide, KATYA, id, False, WHY)
    assert CORRECT not in can(bank, MAREK) and one(look(bank)[1].requests, id).status == "rejected"


def test_an_emergency_that_was_justified_is_closed_by_two_people(bank):
    for person in (KATYA, AMARA):
        do(bank, access.decide, person, 1, True, WHY)
    _, book = look(bank)
    assert one(book.requests, 1).status == "approved" and len([a for a in book.access if a.request == 1]) == 1


def test_a_move_in_the_meantime_stops_an_approval(bank):
    """The request fitted when it was made. What counts is whether it still fits when it is given."""
    id = do(bank, access.ask, ELIN, PRIYA, WHY, role="role:payment-release")
    move(bank, KATYA, PRIYA, role=PLATFORM)
    assert one(look(bank)[1].requests, id).status == "withdrawn"


@needs_postgres
@pytest.mark.parametrize("empty_db", ["postgres"], indirect=True)
def test_two_last_approvals_at_once_give_access_once(bank):
    do(bank, access.decide, KATYA, WAITING, True, WHY)

    def approve(person):
        try:
            do(bank, access.decide, person, WAITING, True, WHY)
            return "done"
        except (Refused, store.Conflict):
            return "refused"

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(approve, (JONAS, AMARA))) == ["done", "refused"]
    assert len([a for a in look(bank)[1].access if a.request == WAITING]) == 1


# --- moving, leaving, joining ----------------------------------------------


def move(bank, person, who, **kw):
    r, book = look(bank)
    return do(bank, access.carry_out, person, who, plan_change(r, book, who, **kw).seal, WHY, **kw)


def test_a_mover_loses_the_old_access_at_once_and_waits_for_the_new(bank):
    move(bank, KATYA, PRIYA, role=PLATFORM)
    r, book = look(bank)
    assert can(bank, PRIYA) == set() and CREATE not in can(bank, AGENT)
    assert r.records[PRIYA]["department"] == "Technology Operations"
    made = next(q for q in book.requests if q.identity == PRIYA and q.status == "open")
    assert not [x for x in r.links if x.source == PRIYA and x.relation == "uses"]
    do(bank, access.decide, HENRIK, made.id, True, WHY)
    assert can(bank, PRIYA) == {"app:core-ledger#view-ledger", "app:access-vault#check-out"}
    assert {x.target for x in look(bank)[0].links if x.source == PRIYA and x.relation == "uses"} == {
        "app:core-ledger", "app:access-vault"}


def test_what_was_passed_on_does_not_come_back_with_new_access(bank):
    do(bank, access.end_access, KATYA, 1, WHY)
    assert CREATE not in can(bank, AGENT)
    again = do(bank, access.ask, JONAS, PRIYA, WHY, role="role:payment-operations")
    do(bank, access.decide, KATYA, again, True, WHY)
    if one(look(bank)[1].requests, again).status == "open":  # she still releases payments, so security has to agree
        do(bank, access.decide, AMARA, again, True, WHY)
    assert CREATE in can(bank, PRIYA) and CREATE not in can(bank, AGENT)
    assert "no longer passed on" in actions(bank, AGENT)


def test_a_plan_that_is_out_of_date_is_not_carried_out(bank):
    r, book = look(bank)
    seal = plan_change(r, book, PRIYA, role=PLATFORM).seal
    do(bank, access.end_access, KATYA, 2, WHY)
    with pytest.raises(store.Conflict, match="have changed"):
        do(bank, access.carry_out, KATYA, PRIYA, seal, WHY, role=PLATFORM)
    assert CREATE in can(bank, PRIYA)


@pytest.mark.parametrize("person", [PRIYA, SOFIA, HENRIK])
def test_not_everybody_moves_people(unchanged, person):
    with pytest.raises(Refused, match="never oneself"):
        move(unchanged, person, PRIYA, role=PLATFORM)


def test_the_department_is_not_changed_behind_the_back_of_the_process(unchanged):
    version = look(unchanged)[0].records[PRIYA].version
    with pytest.raises(Refused, match="is a move"):
        do(unchanged, store.change, PRIYA, version, {"department": "Technology Operations"}, WHY)


def test_a_leaver_loses_everything(bank):
    move(bank, ELIN, KATYA, leaving=True)
    r, book = look(bank)
    assert r.records[KATYA].status == "left" and can(bank, KATYA) == set()
    assert not [d for d in book.passed if KATYA in (d.giver, d.receiver) and d.on(TODAY)]
    assert "app:payments-hub#release-payment" not in can(bank, AGENT)
    assert "left" in actions(bank, KATYA)


def test_somebody_who_left_with_access_still_open_can_be_closed(bank):
    end = next(a for a in look(bank)[1].access if a.identity == "human:nora-aziz")
    do(bank, access.end_access, JONAS, end.id, WHY)
    assert not look(bank)[1].held("human:nora-aziz", TODAY)
    with pytest.raises(store.Conflict):
        do(bank, access.end_access, JONAS, end.id, WHY)


def join(bank, person, id="human:new-one", **more):
    values = {"type": "employee", "department": "Payments", "purpose": "Enters payments", "privileged": False, **more}
    do(bank, access.join, person, id, "New One", values, KATYA, "role:payment-operations", WHY)


def test_a_joiner_has_nothing_before_the_approval(bank):
    join(bank, JONAS)
    assert can(bank, "human:new-one") == set()
    q = next(q for q in look(bank)[1].requests if q.identity == "human:new-one")
    do(bank, access.decide, KATYA, q.id, True, WHY)
    assert CREATE in can(bank, "human:new-one")


def test_joiners_that_are_refused(unchanged):
    for person, more in ((SOFIA, {}), (KATYA, {"type": "agent"}), (KATYA, {"department": "Customer Service"})):
        with pytest.raises(Refused):
            join(unchanged, person, **more)
    assert "human:new-one" not in look(unchanged)[0].records  # the whole step is undone, not half of it


@pytest.mark.parametrize("source,target", [(PRIYA, PRIYA), (PRIYA, HENRIK), (ELIN, PRIYA), (AGENT, ELIN), (ELIN, AGENT)])
def test_impossible_line_managers(unchanged, source, target):
    with pytest.raises(Refused):
        do(unchanged, store.connect, source, "reports-to", target, WHY)


# --- reviews ---------------------------------------------------------------


def test_a_review_lists_everything_and_closes_only_when_complete(bank):
    id = do(bank, access.open_review, JONAS, "Everything", "all", date(2026, 12, 20))
    r, book = look(bank)
    items = one(book.reviews, id).items
    assert {i.access for i in items} == {a.id for a in book.access if a.on(TODAY)}
    with pytest.raises(Refused, match="still missing"):
        do(bank, access.close_review, JONAS, id)
    for i in items:
        do(bank, access.judge, JONAS if i.identity != JONAS else AMARA, i.id, i.identity != PRIYA, WHY)
    assert can(bank, PRIYA) == set() and can(bank, SOFIA)
    do(bank, access.close_review, JONAS, id)
    with pytest.raises(store.Conflict):
        do(bank, access.close_review, JONAS, id)
    assert look(bank)[1].review_due(next(a for a in book.access if a.identity == SOFIA)) == date(2027, 12, 1)


def test_nobody_reviews_their_own_access(bank):
    id = do(bank, access.open_review, JONAS, "Everything", "all", date(2026, 12, 20))
    mine = next(i for i in one(look(bank)[1].reviews, id).items if i.identity == JONAS)
    with pytest.raises(Refused, match="never oneself"):
        do(bank, access.judge, JONAS, mine.id, True, WHY)
    with pytest.raises(sa.exc.IntegrityError), bank.begin() as conn:
        conn.execute(sa.update(t.review_items).where(t.review_items.c.id == mine.id).values(
            person=JONAS, keep=True, reason=WHY, day=TODAY))


def test_a_decision_in_a_review_is_final(bank):
    item = next(i for i in look(bank)[1].reviews[0].items if i.keep is None)
    do(bank, access.judge, JONAS, item.id, True, WHY)
    with pytest.raises(store.Conflict):
        do(bank, access.judge, AMARA, item.id, False, WHY)


@pytest.mark.parametrize("person,scope,due", [(SOFIA, "all", date(2026, 12, 9)), (JONAS, "some", date(2026, 12, 9)),
                                             (JONAS, "all", date(2026, 11, 9))])
def test_reviews_that_cannot_be_opened(unchanged, person, scope, due):
    with pytest.raises(Refused):
        do(unchanged, access.open_review, person, "A review", scope, due)


def test_every_step_is_refused_without_a_reason(unchanged):
    for step, *args in ((access.ask, SOFIA, SOFIA), (access.decide, KATYA, WAITING, True), (access.end_access, KATYA, 1),
                        (access.withdraw, HENRIK, WAITING), (access.judge, JONAS, 3, True),
                        (access.carry_out, KATYA, PRIYA, "x")):
        with pytest.raises(Refused):
            do(unchanged, step, *args, "  ")


def test_steps_about_something_unknown(unchanged):
    for step, *args in ((access.ask, SOFIA, "human:nobody"), (access.decide, KATYA, 99, True), (access.end_access, KATYA, 99),
                        (access.withdraw, HENRIK, 99), (access.judge, JONAS, 99, True)):
        with pytest.raises(store.Unknown):
            do(unchanged, step, *args, WHY)


def test_a_bank_from_before_access_governance_gets_it_and_keeps_its_changes(bank):
    with bank.begin() as conn:
        for table in reversed(t.TABLES):
            if table.name != "gov_decisions":  # it is empty, and refuses to be deleted from
                conn.execute(sa.delete(table))
        store.change(conn, ID, "sam", SOFIA, 1, {"purpose": "Changed by somebody"}, WHY)
    assert "access rights" in add_bank(bank)[0] and add_bank(bank) == []
    r, book = look(bank)
    assert r.records[SOFIA]["purpose"] == "Changed by somebody" and book.held(SOFIA, TODAY)


def test_a_login_gets_its_organisation_from_the_command_line(bank, monkeypatch, capsys):
    with bank.begin() as conn:
        conn.execute(sa.insert(users).values(username="ana", password_hash="x", role="analyst", active=True, token_version=1,
                                             created_at=datetime.now(UTC)))
    monkeypatch.setenv("TRUSTTRACE_DATABASE_URL", bank.url.render_as_string(hide_password=False))
    monkeypatch.setenv("TRUSTTRACE_JWT_SECRET", "x" * 40)
    main(["add-member", ID, "ana", "--person", KATYA])
    assert "ana now belongs to halden-bank" in capsys.readouterr().out
    with bank.connect() as conn:
        assert access.acting_person(conn, ID, "ana", None) == KATYA
    with pytest.raises(SystemExit):
        main(["add-member", ID, "nobody"])


# --- taking back what was passed on ----------------------------------------


@pytest.mark.parametrize("who", [KATYA, SOFIA, JONAS])  # who gave it, who answers for the agent, security
def test_a_passed_on_right_can_be_taken_back(bank, who):
    release = "app:payments-hub#release-payment"
    id = next(d.id for d in look(bank)[1].passed if d.permission == release)
    do(bank, access.take_back, who, id, WHY)
    assert release not in can(bank, AGENT) and release in can(bank, KATYA) and "no longer passed on" in actions(bank, KATYA)
    with pytest.raises(store.Conflict, match="already ended"):
        do(bank, access.take_back, who, id, WHY)


def test_taking_back_is_not_for_everybody(unchanged):
    id = look(unchanged)[1].passed[1].id
    for who, says in ((MAREK, "whoever passed it on"), (AGENT, "active employee")):
        with pytest.raises(Refused, match=says):
            do(unchanged, access.take_back, who, id, WHY)
    with pytest.raises(store.Unknown):
        do(unchanged, access.take_back, KATYA, 999, WHY)
