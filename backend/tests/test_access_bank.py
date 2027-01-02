"""Access at Halden Bank: the planted gaps, conflicts through delegation, and plans for moving, leaving and joining."""

from dataclasses import replace
from datetime import date, timedelta

import pytest
import sqlalchemy as sa
from sqlalchemy.pool import StaticPool

from trusttrace.db.engine import migrate
from trusttrace.governance import store
from trusttrace.governance.access.lifecycle import plan_change
from trusttrace.governance.access.model import Access, AccessRequest, Passed
from trusttrace.governance.access.rules import (
    RULES,
    access_questions,
    conflicts,
    deciders,
    effective,
    objections,
    steps_needed,
)
from trusttrace.governance.access.store import load_book
from trusttrace.governance.bank import ID, seed_bank
from trusttrace.governance.model import Refused

PRIYA, KATYA, HENRIK, AGENT = "human:priya-nair", "human:katya-moreno", "human:henrik-solberg", "agent:customer-assist"
CREATE, RELEASE = "app:payments-hub#create-payment", "app:payments-hub#release-payment"
ADMIN = "app:payments-hub#administer"
PLATFORM = "role:platform-operations"
PLANTED = {
    ("duties-in-one-hand", AGENT),
    ("duties-in-one-hand", PRIYA),
    ("standing-privilege", "human:marek-dvorak"),
    ("access-not-approved", "human:marek-dvorak"),
    ("confirmation-overdue", "human:marek-dvorak"),
    ("review-not-finished", "human:marek-dvorak"),
    ("access-after-leaving", "human:nora-aziz"),
    ("emergency-not-reviewed", HENRIK),
    ("not-used", PRIYA),
}


@pytest.fixture(scope="module")
def bank():
    engine = sa.create_engine("sqlite://", poolclass=StaticPool)
    migrate(engine)
    with engine.begin() as conn:
        seed_bank(conn)
        return store.load(conn, ID), load_book(conn, ID)


def asked(r, book) -> set[tuple[str, str]]:
    return {(q.rule, q.record) for q in access_questions(r, book)}


def plus(book, *access):
    made = (Access(900 + i, who, None, p, "standing", date(2026, 11, 1), reason="t", approved_by="human:amara-diallo")
            for i, (who, p) in enumerate(access))
    return replace(book, access=(*book.access, *made))


def passed_on(book, *rows):
    return replace(book, passed=tuple(Passed(900 + i, *row, date(2026, 11, 1)) for i, row in enumerate(rows)))


def test_exactly_the_planted_gaps_are_found(bank):
    assert asked(*bank) == PLANTED


def test_rules_without_a_planted_gap_can_fire_too(bank):
    r, book = bank
    fired = {rule for rule, _ in PLANTED}
    sofia = r.records["human:sofia-lind"]
    moved = replace(r, records={**r.records, sofia.id: replace(sofia, values={**sofia.values, "department": "Payments"})})
    fired |= {rule for rule, _ in asked(moved, book) - PLANTED}
    none = replace(book, access=tuple(a for a in book.access if a.identity != "human:sofia-lind"))
    assert ("use-without-access", "human:sofia-lind") in asked(r, none)
    assert fired | {"use-without-access"} == set(RULES)


# --- duties in one hand -----------------------------------------------------


def test_a_conflict_that_only_exists_through_delegation_names_both_routes(bank):
    r, book = bank
    direct = replace(book, passed=())
    assert ("duties-in-one-hand", AGENT) not in asked(r, direct)  # its own access is harmless
    found = next(q for q in access_questions(r, book) if q.record == AGENT)
    assert "Create a payment: Priya Nair, who passed it on to Customer Assist agent" in found.what
    assert "Release a payment: Katya Moreno, who passed it on to Customer Assist agent" in found.what
    assert set(found.involved) == {PRIYA, KATYA, "app:payments-hub"}


def test_a_direct_conflict_is_found_and_a_harmless_pair_is_not(bank):
    _, book = bank
    assert [c.id for c, *_ in conflicts(book, {CREATE, RELEASE})] == ["create-and-release"]
    assert conflicts(book, {CREATE, "app:payments-hub#view-payments"}) == []
    assert conflicts(book, {CREATE, "app:core-ledger#correct-booking"}) == []  # halves of two different rules


def test_what_was_passed_on_ends_when_the_giver_loses_it(bank):
    r, book = bank
    assert CREATE in effective(r, book)[AGENT]
    less = replace(book, access=tuple(a for a in book.access if a.identity != PRIYA))
    assert CREATE not in effective(r, less)[AGENT]
    assert ("duties-in-one-hand", AGENT) not in asked(r, less)


def test_nobody_passes_on_what_they_do_not_hold(bank):
    r, book = bank
    made = passed_on(book, ("human:sofia-lind", AGENT, RELEASE))
    assert RELEASE not in effective(r, made)[AGENT]


def test_somebody_who_is_not_active_can_do_nothing(bank):
    r, book = bank
    assert "human:nora-aziz" not in effective(r, book)


def test_access_counts_up_to_its_end_and_not_on_it(bank):
    r, book = bank
    oliver = "human:oliver-kent"
    assert effective(r, book, date(2026, 12, 31))[oliver]
    assert oliver not in effective(r, book, date(2027, 1, 1))
    assert oliver not in effective(r, book, date(2026, 11, 1))


# --- who decides ------------------------------------------------------------


def request(identity, by, *, role=None, permission=None, basis="standing"):
    return AccessRequest(1, identity, role, permission, basis, None, by, "x", "open", date(2026, 12, 1))


def test_far_reaching_or_conflicting_access_needs_a_second_person(bank):
    r, book = bank
    clean = replace(book, access=tuple(a for a in book.access if a.permission != RELEASE), passed=())
    assert set(steps_needed(r, clean, request("human:sofia-lind", KATYA, permission=CREATE))) == {"owner"}
    assert set(steps_needed(r, clean, request(PRIYA, KATYA, permission=RELEASE))) == {"owner", "security"}
    assert set(steps_needed(r, clean, request(HENRIK, HENRIK, permission=ADMIN))) == {"owner", "security"}


def test_a_conflict_through_delegation_also_needs_the_second_person(bank):
    r, book = bank
    half = replace(book, passed=tuple(d for d in book.passed if d.permission == CREATE))
    assert "security" in steps_needed(r, half, request(AGENT, KATYA, permission=RELEASE))


def test_nobody_decides_for_themselves(bank):
    r, book = bank
    mine = request(KATYA, KATYA, permission=CREATE)
    assert deciders(r, book, mine, "owner") == ["human:elin-sandvik"]
    jonas = request("human:sofia-lind", "human:jonas-feld", permission=CREATE)
    assert deciders(r, book, jonas, "security") == ["human:amara-diallo"]


@pytest.mark.parametrize("who,role,permission,basis,words", [
    ("human:sofia-lind", PLATFORM, None, "standing", "only for the department Technology Operations"),
    ("svc:payments-hub", "role:payment-operations", None, "standing", "not for the type"),
    ("human:oliver-kent", None, "app:payments-hub#administer", "temporary", "not given to people from outside"),
    (HENRIK, None, "app:payments-hub#administer", "standing", "limited time only"),
    ("human:oliver-kent", None, "app:core-ledger#view-ledger", "standing", "restricted data"),
])
def test_attributes_rule_access_out(bank, who, role, permission, basis, words):
    r, book = bank
    found = objections(r, book, r.records[who], role=book.roles.get(role), permission=permission, basis=basis)
    assert any(words in x for x in found), found


# --- plans ------------------------------------------------------------------


def test_the_mover_from_payments_to_technology_operations(bank):
    """The example of the project brief, with every point it asks for."""
    plan = plan_change(*bank, PRIYA, role=PLATFORM)
    got = {i.what: i for i in plan.items}
    assert {k: v.action for k, v in got.items()} == {
        "Payment operations": "remove", "Release a payment": "remove", "Platform operations": "request"}
    assert (plan.kind, plan.department) == ("mover", "Technology Operations")
    assert "nothing" not in got["Platform operations"].approval and "Needs an approval" in got["Platform operations"].approval
    assert got["Payment operations"].applications == ("Core Ledger", "Customer Profile", "Payments Hub")
    assert got["Release a payment"].owners == ("Elin Sandvik", "Katya Moreno")
    assert got["Release a payment"].approval == "Approved by Elin Sandvik"
    assert "counts until 2027-07-06" in got["Release a payment"].confirmation
    assert "Administer the ledger database" in plan.possible  # far-reaching rights are never part of the move itself
    assert len(plan.conflicts_if_nothing_removed) == 1 and plan.conflicts_afterwards == ()
    assert plan.passed_on == ("Customer Assist agent can create a payment only through Priya Nair",)
    assert all(i.why for i in plan.items) and plan.implications
    assert set(plan.allowed) == {KATYA, "human:jonas-feld", "human:amara-diallo"} and PRIYA not in plan.allowed


def test_what_the_new_role_needs_too_is_kept(bank):
    r, book = bank
    had = plus(book, (PRIYA, "app:core-ledger#view-ledger"))
    plan = plan_change(r, had, PRIYA, role=PLATFORM)
    kept = [i for i in plan.items if i.action == "keep"]
    assert [i.what for i in kept] == ["See accounts and bookings"] and "needs it too" in kept[0].why


def test_overdue_confirmation_and_missing_approval_are_shown(bank):
    plan = plan_change(*bank, "human:marek-dvorak", leaving=True)
    got = {i.what: i for i in plan.items}
    assert got["Administer the Payments Hub"].approval == "No approval on record"
    assert "overdue since 2026-05-31" in got["Administer the ledger database"].confirmation


def test_a_leaver_keeps_nothing_and_leaves_duties_behind(bank):
    plan = plan_change(*bank, KATYA, leaving=True)
    assert {i.action for i in plan.items} == {"remove"} and plan.kind == "leaver"
    assert any("Payments Hub" in x for x in plan.responsibilities)
    assert plan.reports == ("Priya Nair",)
    assert plan.passed_on == ("Customer Assist agent can release a payment only through Katya Moreno",)


def test_somebody_without_access_is_a_joiner(bank):
    r, book = bank
    empty = replace(book, access=tuple(a for a in book.access if a.identity != PRIYA))
    plan = plan_change(r, empty, PRIYA, role="role:payment-operations")
    assert plan.kind == "joiner" and [i.action for i in plan.items] == ["request"]


@pytest.mark.parametrize("who,role", [("human:nobody", PLATFORM), ("app:core-ledger", PLATFORM), (PRIYA, "role:nothing"),
                                      (PRIYA, None), ("human:nora-aziz", PLATFORM), (AGENT, PLATFORM)])
def test_plans_that_make_no_sense_are_refused(bank, who, role):
    with pytest.raises(Refused):
        plan_change(*bank, who, role=role)


def test_the_seal_changes_with_the_plan(bank):
    r, book = bank
    plan = plan_change(r, book, PRIYA, role=PLATFORM)
    later = replace(r, organisation=replace(r.organisation, frozen_on=r.today + timedelta(days=400)))
    assert plan.seal == plan_change(r, book, PRIYA, role=PLATFORM).seal
    assert plan.seal != plan_change(r, plus(book, (PRIYA, CREATE)), PRIYA, role=PLATFORM).seal
    assert plan.seal != plan_change(later, book, PRIYA, role=PLATFORM).seal
