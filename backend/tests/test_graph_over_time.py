from dataclasses import replace
from datetime import timedelta

import pytest

from trusttrace.domain import Perm
from trusttrace.engine.graph import compare, graph_at

AGENT, PARENT = "agent:ledger-sweeper", "agent:reconcile-assistant"


def test_today_holds_every_known_item(company):
    _, _, found = company
    today = graph_at(found)
    assert {n.id for n in today.nodes} == set(found.world.nodes)
    assert {e.status for e in today.edges} == {"declared", "observed", "inferred"}


def test_the_past_contains_nothing_from_its_future(company):
    _, _, found = company
    for days in (30, 90, 200, 350):
        past = graph_at(found, found.world.now - timedelta(days=days))
        ids = {n.id for n in past.nodes}
        assert all(n.created_at <= past.at for n in past.nodes)
        assert all(e.since <= past.at and {e.source, e.target} <= ids for e in past.edges)


def test_the_forgotten_agent_appears_with_its_delegation(company):
    _, _, found = company
    born = found.world.nodes[AGENT].created_at
    before, after = graph_at(found, born - timedelta(days=2)), graph_at(found, born + timedelta(days=1))
    assert AGENT not in {n.id for n in before.nodes}
    changes = compare(before, after)
    assert AGENT in changes.new_nodes
    assert (PARENT, AGENT, "delegates_to") in {e.key for e in changes.new_edges}


def test_comparing_backwards_turns_new_into_gone(company):
    _, _, found = company
    old, new = graph_at(found, found.world.now - timedelta(days=100)), graph_at(found)
    forwards, backwards = compare(old, new), compare(new, old)
    assert forwards.new_edges and set(forwards.new_edges) == set(backwards.gone_edges)
    assert compare(new, new) == compare(old, old)  # no change either way


def test_a_connection_that_gains_a_permission_is_changed_not_new(company):
    _, _, found = company
    w = found.world
    first = next(g for g in w.grants if g.basis == "declared" and g.perm.action == "read")
    extra = replace(first, id="grant-extra", perm=Perm(first.perm.resource, "admin"), granted_at=w.now - timedelta(days=5))
    grown = replace(found, world=replace(w, grants=(*w.grants, extra)))
    changes = compare(graph_at(grown, w.now - timedelta(days=6)), graph_at(grown))
    link = (first.principal, first.perm.resource, "has_access")
    assert [e.key for e in changes.changed_edges] == [link] and "admin" in changes.changed_edges[0].detail
    assert link not in {e.key for e in (*changes.new_edges, *changes.gone_edges)}


def test_api_answers_for_a_date(running):
    get = running.viewer.get
    past = get("/graph", params={"at": "2026-08-01T00:00:00Z"}).json()
    today = get("/graph").json()
    assert AGENT not in {n["id"] for n in past["nodes"]} and AGENT in {n["id"] for n in today["nodes"]}
    changes = get("/graph/changes", params={"since": "2026-08-01T00:00:00Z"}).json()
    assert {n["id"] for n in today["nodes"]} - {n["id"] for n in past["nodes"]} == set(changes["new_nodes"])


@pytest.mark.parametrize("path", [
    "/graph?at=2030-01-01T00:00:00Z", "/graph?at=2026-08-01T00:00:00", "/graph?at=soon", "/graph/changes",
    "/graph/changes?since=2026-10-01T00:00:00Z&until=2026-09-01T00:00:00Z",
    "/graph/changes?since=2026-10-01T00:00:00Z&until=2030-09-01T00:00:00Z"])
def test_impossible_dates_are_refused(running, path):
    assert running.viewer.get(path).status_code == 422
