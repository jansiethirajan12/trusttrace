from datetime import UTC, datetime

from trusttrace.domain import Approval, Delegation, Grant, Node, Perm, World
from trusttrace.engine.authority import (
    authority_inflation,
    circular_trust,
    effective_authority,
    trace_lineage,
)

T = datetime(2026, 1, 1, tzinfo=UTC)
READ, ADMIN = Perm("app:x", "read"), Perm("app:x", "admin")


def small_world(delegations, grants=((("agent:a"), ADMIN), ("agent:a", READ)), approvals=()) -> World:
    nodes = {i: Node(i, "ai_agent", i, T, owner="human:h") for i in ("agent:a", "agent:b", "agent:c")}
    nodes["app:x"] = Node("app:x", "application", "x", T, criticality=5)
    return World(T, nodes, tuple(Grant(f"g{i}", w, p, T) for i, (w, p) in enumerate(grants)),
                 tuple(delegations), (), tuple(approvals), (), (), ())


def test_passthrough_gives_everything_scoped_gives_only_the_list():
    a = effective_authority(small_world([
        Delegation("d1", "agent:a", "agent:b", "passthrough", T),
        Delegation("d2", "agent:b", "agent:c", "scoped", T, frozenset({READ}))]))
    assert set(a["agent:b"]) == {READ, ADMIN}
    assert set(a["agent:c"]) == {READ}
    assert a["agent:c"][READ].chain == ("agent:a", "agent:b", "agent:c")


def test_child_cannot_silently_gain_what_the_parent_lacks():
    d = Delegation("d1", "agent:a", "agent:b", "scoped", T, frozenset({ADMIN}))
    a = effective_authority(small_world([d], grants=(("agent:a", READ),)))
    assert ADMIN not in a["agent:b"]


def test_circular_delegation_finishes_and_is_reported():
    w = small_world([Delegation("d1", "agent:a", "agent:b", "passthrough", T),
                     Delegation("d2", "agent:b", "agent:a", "passthrough", T)])
    assert set(effective_authority(w)["agent:b"]) == {READ, ADMIN}
    assert len(circular_trust(w)) == 1


def test_inflation_arithmetic_by_hand():
    w = small_world([], approvals=[Approval("p", "agent:a", "human:h", frozenset({READ}), T)])
    r = authority_inflation(w, "agent:a", effective_authority(w))
    assert (r.approved, r.unapproved) == (1 * 5, 8 * 5)  # action weight x criticality
    assert round(r.share, 3) == round(40 / 45, 3)


def test_lineage_matches_the_answer_key(company):
    _, truth, found = company
    for (who, perm), chain in truth.lineage.items():
        assert trace_lineage(found.world, who, perm).chain == chain


def test_inflated_identities_match_the_answer_key(company):
    _, truth, found = company
    a = effective_authority(found.world)
    assert {i for i in a if authority_inflation(found.world, i, a).share > 0} == truth.inflated
