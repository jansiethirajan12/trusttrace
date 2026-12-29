from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from trusttrace.db.companies import latest_snapshot
from trusttrace.domain import Perm
from trusttrace.engine.discovery import discover
from trusttrace.engine.snapshots import compare_states
from trusttrace.manage import SeedError, seed
from trusttrace.research.datasets import as_of

EARLIER = date(2026, 9, 1)
BEFORE, AFTER = "halden-freight-seed-7-2026-09-01", "halden-freight-seed-7"


@pytest.fixture(scope="module")
def two(company):
    world = company[0]
    return discover(as_of(world, datetime(2026, 9, 1, tzinfo=UTC))), company[2]


def test_a_state_does_not_differ_from_itself(company):
    c = compare_states(company[2], company[2])
    assert not any(vars(c).values())


def test_gained_power_matches_the_two_states(two):
    from trusttrace.engine.authority import approvals_for, effective_authority

    old, new = (effective_authority(d.world) for d in two)
    changes = {p.identity: p for p in compare_states(*two).power}
    for who in old.keys() | new.keys():
        gained = new.get(who, {}).keys() - old.get(who, {}).keys()
        lost = old.get(who, {}).keys() - new.get(who, {}).keys()
        kept = {p for p in new.get(who, {}).keys() & old.get(who, {}).keys()
                if bool(approvals_for(two[0].world, who, p)) != bool(approvals_for(two[1].world, who, p))}
        assert (who in changes) == bool(gained or lost or kept)
        if who in changes:
            assert {p.perm for p in changes[who].gained} == gained and {p.perm for p in changes[who].lost} == lost


def test_a_deleted_grant_is_reported_although_no_date_shows_it(company):
    """The reason for storing states: a row removed from the records leaves no trace in the later state."""
    world = company[0]
    grant = next(g for g in world.grants if g.active(world.now))
    # Its use in the logs goes too: discovery would rightly conclude from it that the permission still exists
    after = discover(replace(world, grants=tuple(g for g in world.grants if g.id != grant.id), events=tuple(
        e for e in world.events if (e.actor, e.target) != (grant.principal, grant.perm.resource))))
    c = compare_states(company[2], after)
    assert any(p.identity == grant.principal and grant.perm in {x.perm for x in p.lost} for p in c.power)


def test_changed_owner_and_changed_access_are_named(company):
    world = company[0]
    app = next(n for n in world.nodes.values() if n.type == "application" and n.owner)
    grant = next(g for g in world.grants if g.active(world.now) and g.perm.action == "read" and g.ended_at is None)
    more = replace(grant, id="grant-extra", perm=Perm(grant.perm.resource, "admin"))
    c = compare_states(company[2], discover(replace(
        world, nodes={**world.nodes, app.id: replace(app, owner=None)}, grants=(*world.grants, more))))
    assert [(x.id, x.field, x.after) for x in c.changed_nodes] == [(app.id, "owner", None)]
    assert any("admin" in b.detail and "admin" not in a.detail for a, b in c.changed_edges)


@pytest.mark.parametrize("number", [1, 7, 42])
def test_an_earlier_state_can_be_stored_afterwards(db, number):
    seed(db, number)
    seed(db, number, day=EARLIER)
    with db.connect() as conn:
        assert latest_snapshot(conn).label == f"halden-freight-seed-{number}"


@pytest.mark.parametrize("day", [date(2020, 1, 1), date(2026, 12, 1), date(2030, 1, 1)])
def test_a_day_outside_the_records_is_refused(db, day):
    with pytest.raises(SeedError, match="--as-of"):
        seed(db, 7, day=day)


def test_comparison_through_the_api(api):
    seed(api.db, 7)
    seed(api.db, 7, day=EARLIER)
    assert [(s["label"], s["current"]) for s in api.viewer.get("/snapshots").json()] == [(AFTER, True), (BEFORE, False)]
    got = api.viewer.get("/snapshots/compare", params={"before": BEFORE, "after": AFTER}).json()
    assert got["before"]["snapshot"] == BEFORE and got["after"] == api.viewer.get("/overview").json()
    agent = next(i for i in got["identities"] if i["identity"] == "agent:ledger-sweeper")
    assert agent["drift_after"] == api.viewer.get("/identities/agent:ledger-sweeper/drift").json()["score"]
    for wrong, code in (((AFTER, BEFORE), 422), ((AFTER, AFTER), 422), (("nothing", AFTER), 404)):
        answer = api.viewer.get("/snapshots/compare", params=dict(zip(("before", "after"), wrong, strict=True)))
        assert answer.status_code == code
