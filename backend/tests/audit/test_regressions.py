"""One test per defect of the Phase 1 audit. Each failed before its fix; the numbers are those of the findings register."""

from datetime import timedelta

import pytest

from audit.worlds import ADMIN, NOW, READ, WRITE, approve, company, day, grant, mint, passes, use
from trusttrace.domain import Credential, Dependency, Event, Node, Perm
from trusttrace.engine.authority import approvals_for, circular_trust, effective_authority, trace_lineage
from trusttrace.engine.discovery import discover
from trusttrace.engine.graph import graph_at


def held(world, at=None):
    full = discover(world).world
    return {who: set(perms) for who, perms in effective_authority(full, at).items() if perms}


def test_p1_001_a_permission_that_was_ended_does_not_come_back_through_its_old_use():
    w = company([grant("agent:a", ADMIN, end=20)], events=[use("agent:a", ADMIN, at=10)])
    assert held(w) == {}


def test_p1_001_but_use_after_the_end_is_still_reported():
    w = company([grant("agent:a", ADMIN, end=20)], events=[use("agent:a", ADMIN, at=25)])
    assert held(w) == {"agent:a": {ADMIN}}


def test_p1_002_a_child_loses_what_its_parent_lost():
    w = company([grant("agent:a", ADMIN, end=20)], [passes("d", "agent:a", "agent:b", ADMIN)])
    assert held(w) == {}


def test_p1_003_a_refused_token_request_gives_nothing():
    w = company([grant("agent:a")], events=[mint("agent:a", "agent:b", READ, success=False)])
    found = discover(w)
    assert "agent:b" not in held(w) and not found.hidden


def test_p1_004_one_strange_log_line_does_not_stop_the_analysis():
    from trusttrace.api.analysis import Analysis
    from trusttrace.config import Config
    for odd in (use("agent:a", Perm("app:nobody-registered", "read")), use("agent:a", Perm("app:x", "launch")),
                use("no-colon", READ)):
        assert Analysis(company([grant("agent:a")], events=[odd, use("agent:a")]), "odd", Config())


def test_p1_005_a_company_without_logs_can_be_analysed():
    from trusttrace.api.analysis import Analysis
    from trusttrace.config import Config
    assert Analysis(company([grant("agent:a")]), "silent", Config())
    assert Analysis(company([grant("agent:a")], events=[use("agent:a"), use("agent:b")] * 6), "one moment", Config())


def test_p1_006_an_identity_that_only_received_a_token_is_discovered():
    found = discover(company([grant("agent:a")], events=[mint("agent:a", "agent:ghost", READ)]))
    assert "agent:ghost" in {i.subject for i in found.issues if i.rule == "unregistered-identity"}


def test_p1_007_the_story_of_a_permission_does_not_depend_on_the_order_of_the_records():
    steps = [passes("d1", "agent:a", "agent:b", WRITE), passes("d2", "agent:b", "agent:c", WRITE)]
    stories = [effective_authority(discover(company(delegations=d)).world)["agent:c"][WRITE].chain
               for d in (steps, steps[::-1])]
    assert stories == [("agent:a", "agent:b", "agent:c")] * 2


def test_p1_008_a_persons_own_permission_is_accounted_for_by_that_person():
    line = trace_lineage(company([grant("human:h")]), "human:h", READ)
    assert line.origin == "human:h" and line.chain == ("human:h",)


def test_p1_009_the_lineage_names_the_credential_that_was_really_used():
    creds = (Credential("cred:old", "agent:a", day(0)), Credential("cred:new", "agent:a", day(0)))
    w = company([grant("agent:a")], events=[use("agent:a", credential="cred:new")], credentials=creds)
    assert trace_lineage(w, "agent:a", READ).credentials == ("cred:new",)


def test_p1_010_nobody_can_approve_their_own_power():
    w = company([grant("agent:a", ADMIN)], approvals=[approve("agent:a", ADMIN, by="agent:a")])
    assert approvals_for(w, "agent:a", ADMIN) is None


def test_p1_011_every_connection_on_the_map_can_be_traced_to_a_record():
    nodes = {"svc:x": Node("svc:x", "service_account", "x", day(0), owner="human:h")}
    from dataclasses import replace
    w = company([grant("agent:a")], dependencies=(Dependency("app:x", "agent:a", day(0)),))
    w = replace(w, nodes={**w.nodes, **nodes, "app:x": replace(w.nodes["app:x"], runs_as="svc:x")})
    assert all(e.evidence for e in graph_at(discover(w)).edges)


@pytest.mark.timeout(20)
def test_p1_012_many_loops_do_not_freeze_the_search():
    names = "abcdefghijklmnop"
    everyone = [passes(f"d-{a}{b}", f"agent:{a}", f"agent:{b}") for a in names for b in names if a != b]
    loops = circular_trust(company(delegations=everyone, agents=names))
    assert 1 <= len(loops) <= 100


def test_p1_013_an_earlier_state_does_not_know_the_later_owner():
    from dataclasses import replace

    from trusttrace.research.datasets import as_of
    change = Event("", day(20), "registry-log", "owner.changed", "human:new", "agent:a", "take-ownership", old_value="human:h")
    w = company([grant("agent:a", end=25)], events=[change])
    w = replace(w, nodes={**w.nodes, "human:new": Node("human:new", "human", "new", day(0)),
                          "agent:a": replace(w.nodes["agent:a"], owner="human:new")})
    then = as_of(w, day(10))
    assert then.nodes["agent:a"].owner == "human:h"
    assert then.grants[0].ended_at is None  # nobody knew yet that it would end
    assert as_of(w, NOW - timedelta(days=5)).nodes["agent:a"].owner == "human:new"


def test_p1_014_an_agent_that_renews_its_own_token_delegates_nothing():
    w = company([grant("agent:a")], events=[mint("agent:a", "agent:a", ADMIN)])
    found = discover(w)
    assert held(w) == {"agent:a": {READ}} and not found.hidden and not found.world.delegations


def test_p1_015_a_second_route_is_named_even_if_the_first_receiver_is_also_the_source():
    """b hands out what it never had, and gets it back from a, twice. Ending one of the two changes nothing."""
    w = discover(company(events=[mint("agent:b", "agent:a", ADMIN, at=5), mint("agent:a", "agent:b", ADMIN, at=6),
                                 mint("agent:a", "agent:b", ADMIN, at=7)])).world
    assert trace_lineage(w, "agent:b", ADMIN).other_sources == ("dlg-ev-3",)


def test_p1_016_a_planned_connection_with_several_permissions_is_drawn_once(company):
    edges = [e for e in graph_at(company[2], planned=True).edges if e.status == "planned"]
    assert edges and len({e.key for e in edges}) == len(edges)


@pytest.mark.parametrize("ids", [("d0", "d1"), ("d1", "d0")])
def test_p1_033_only_the_source_is_blamed_if_two_delegations_begin_at_the_same_moment(ids):
    """agent:c only handed on what agent:b had given it. Which record has the smaller id must not matter."""
    on, first = ids
    w = discover(company([], [passes(on, "agent:c", "agent:a", READ), passes(first, "agent:b", "agent:c", READ)])).world
    assert {d.id: d.beyond_parent for d in w.delegations} == {on: frozenset(), first: {READ}}
    assert [READ in effective_authority(w)[f"agent:{a}"] for a in "abc"] == [True, False, True]


def test_p1_033_a_circle_from_nowhere_has_exactly_one_source():
    w = discover(company([], [passes("d0", "agent:c", "agent:a", READ), passes("d1", "agent:b", "agent:c", READ),
                              passes("d2", "agent:c", "agent:b", READ)])).world
    marked = {d.id for d in w.delegations if d.beyond_parent}
    assert len(marked) == 1 and marked <= {"d1", "d2"}  # agent:a gives nothing to anybody, so it is never the source
