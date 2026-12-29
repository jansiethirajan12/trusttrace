"""PART 4: rules that must hold for EVERY company. Hypothesis invents hundreds of small ones and looks for a counterexample.

`can` below is a second, deliberately naive calculation of who holds what. It shares no code and no method with the engine:
the engine pushes permissions down until nothing changes, this one walks up from the holder and tries every route.
"""

import os
from dataclasses import replace
from datetime import timedelta

from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from audit.worlds import ADMIN, NOW, READ, WRITE, approve, company, day, grant, mint, passes, use
from trusttrace.api.analysis import Analysis
from trusttrace.config import Config
from trusttrace.db.companies import content_hash
from trusttrace.domain import Event, Perm
from trusttrace.engine.attack import rehearse
from trusttrace.engine.attenuation import check_delegations
from trusttrace.engine.authority import authority_inflation, circular_trust, effective_authority, trace_lineage
from trusttrace.engine.detections import detect
from trusttrace.engine.discovery import discover
from trusttrace.engine.graph import compare, graph_at
from trusttrace.engine.remediation import ContainmentLab, Fix, apply_fix
from trusttrace.ledger.chain import Entry, Ledger

# More examples find rarer mistakes: P1-033 slipped through several runs with 150. AUDIT_EXAMPLES=3000 searches deeper
SOME = settings(max_examples=int(os.environ.get("AUDIT_EXAMPLES", "150")), deadline=None,
                suppress_health_check=[HealthCheck.too_slow])
who = st.sampled_from([f"agent:{a}" for a in "abcde"])
perm = st.sampled_from([READ, WRITE, ADMIN])
start = st.integers(0, 28)
ends = st.one_of(st.none(), st.integers(1, 29))


@st.composite
def worlds(draw, events=True):
    def period():
        a, b = draw(start), draw(ends)
        assume(b is None or a < b)
        return a, b
    grants, delegations = [], []
    for i in range(draw(st.integers(0, 5))):
        a, b = period()
        grants.append(grant(draw(who), draw(perm), a, b, id=f"g{i}"))
    for i in range(draw(st.integers(0, 6))):
        a, b = period()
        delegations.append(passes(f"d{i}", draw(who), draw(who), *draw(st.sets(perm, max_size=3)), start=a, end=b))
    approvals = [replace(approve(draw(who), draw(perm), by=draw(st.sampled_from(["human:h", "agent:a"]))), id=f"p{i}")
                 for i in range(draw(st.integers(0, 4)))]
    log = [draw(st.one_of(st.builds(use, who, perm, st.integers(0, 29), st.booleans()),
                          st.builds(lambda a, b, p, t: mint(a, b, p, at=t), who, who, perm, st.integers(0, 29))))
           for _ in range(draw(st.integers(0, 8)) if events else 0)]
    return company(grants, delegations, approvals, log)


def can(w, holder, p, at=NOW, seen=frozenset()):
    """The naive reference calculation."""
    if holder in seen:
        return False
    if any(g.principal == holder and g.perm == p and g.active(at) for g in w.grants):
        return True
    return any(d.child == holder and d.active(at) and (
        p in d.beyond_parent or ((d.mode == "passthrough" or p in d.scope) and can(w, d.parent, p, at, seen | {holder})))
        for d in w.delegations)


@SOME
@given(worlds(), start)
def test_effective_permissions_agree_with_the_naive_calculation(w, n):
    for world in (w, discover(w).world):
        for at in (NOW, day(n)):
            held = effective_authority(world, at)
            for agent in "abcde":
                for p in (READ, WRITE, ADMIN):
                    assert (p in held[f"agent:{agent}"]) == can(world, f"agent:{agent}", p, at)


@SOME
@given(worlds())
def test_every_chain_is_a_real_and_shortest_route(w):
    w = discover(w).world
    held, by_id = effective_authority(w), {d.id: d for d in w.delegations}
    for holder, perms in held.items():
        for p, h in perms.items():
            # Who hands out what they never had is not a holder, and may well get it back from the receiver
            holders = h.chain[1:] if h.basis == "beyond-parent" else h.chain
            assert h.chain[-1] == holder and len(set(holders)) == len(holders)
            assert [(by_id[i].parent, by_id[i].child) for i in h.delegations] == list(zip(h.chain, h.chain[1:], strict=False))
            for i, link in enumerate(h.delegations):  # each step may really hand it on
                d = by_id[link]
                assert d.active(NOW) and (d.mode == "passthrough" or p in d.scope or p in d.beyond_parent)
                assert p in held[d.parent] or (i == 0 and p in d.beyond_parent)
            shorter = [d for d in w.delegations if d.child == holder and d.active(NOW) and p in held[d.parent]
                       and (d.mode == "passthrough" or p in d.scope) and len(held[d.parent][p].chain) + 1 < len(h.chain)]
            assert not shorter


@SOME
@given(worlds(events=False))
def test_a_child_never_gets_more_than_its_parent_could_give(w):
    """Attenuation. Without grants of its own, a child holds a subset of what its parents hold plus what was marked."""
    w = discover(w).world
    held = effective_authority(w)
    for c in check_delegations(w, held):
        assert c.received <= held[c.delegation.parent].keys() | c.beyond_parent
        assert c.beyond_parent <= c.delegation.scope
        assert (c.verdict == "expands authority") == bool(c.beyond_parent)
        for p in c.beyond_parent:  # it is only called an expansion if the parent had it neither then nor now by itself
            others = replace(w, delegations=tuple(d for d in w.delegations if d.id != c.delegation.id))
            assert not can(others, c.delegation.parent, p, c.delegation.created_at)
    marked = {p for d in w.delegations for p in d.beyond_parent}
    granted = {g.perm for g in w.grants if g.active(NOW)}
    assert {p for perms in held.values() for p in perms} <= marked | granted, "power appeared from nowhere without a mark"


@SOME
@given(worlds(), st.randoms())
def test_the_order_of_records_changes_nothing(w, rng):
    def shuffled(records):
        records = list(records)
        rng.shuffle(records)
        return tuple(records)
    mixed = replace(w, grants=shuffled(w.grants), delegations=shuffled(w.delegations), approvals=shuffled(w.approvals))
    a, b = effective_authority(discover(w).world), effective_authority(discover(mixed).world)
    simple = lambda held: {i: {p: (h.chain, h.basis) for p, h in x.items()} for i, x in held.items() if x}  # noqa: E731
    assert simple(a) == simple(b)


@SOME
@given(worlds(events=False), st.integers(0, 5))
def test_taking_something_away_never_gives_anybody_more(w, n):
    before = effective_authority(w)
    for smaller in (replace(w, grants=w.grants[:n] + w.grants[n + 1:]),
                    replace(w, delegations=w.delegations[:n] + w.delegations[n + 1:]),
                    apply_fix(w, Fix("disable-identity", "agent:a")),
                    apply_fix(w, Fix("revoke-permission", "agent:b", READ))):
        after = effective_authority(smaller)
        assert all(after[i].keys() <= before[i].keys() for i in list(after))


@SOME
@given(worlds())
def test_removing_the_shown_route_only_helps_if_no_other_source_is_named(w):
    w = discover(w).world
    held = effective_authority(w)
    for holder, perms in held.items():
        for p, h in perms.items():
            line = trace_lineage(w, holder, p, held)
            shown = h.delegations[-1] if h.delegations else h.grant
            without = replace(w, grants=tuple(g for g in w.grants if g.id != shown),
                              delegations=tuple(d for d in w.delegations if d.id != shown))
            assert (p in effective_authority(without)[holder]) == bool(line.other_sources)


@SOME
@given(worlds())
def test_inflation_and_detections_follow_from_the_approvals(w):
    found = discover(w)
    w, held = found.world, effective_authority(found.world)
    rules = {(d.rule, d.subject) for d in detect(found)}
    for holder in list(held):
        approved = {p for a in w.approvals if a.subject == holder and a.approver != holder and a.granted_at <= NOW
                    for p in a.scope}
        i = authority_inflation(w, holder, held)
        assert {p for p, _ in i.excess} == held[holder].keys() - approved and 0 <= i.share <= 1
        direct = {g.perm for g in w.grants if g.principal == holder and g.active(NOW) and g.basis == "declared"}
        assert (("unapproved-permission", holder) in rules) == bool(direct - approved)


@SOME
@given(worlds(events=False))
def test_loops_are_found_exactly_when_somebody_can_reach_themselves(w):
    links = {(d.parent, d.child) for d in w.delegations if d.active(NOW)}
    reach = set(links)
    while more := {(a, d) for a, b in reach for c, d in links if b == c} - reach:
        reach |= more
    inside = {a for a, b in reach if a == b}
    loops = circular_trust(w)
    assert bool(loops) == bool(inside) and {x for loop in loops for x in loop} <= inside
    for loop in loops:
        assert set(zip(loop, [*loop[1:], loop[0]], strict=True)) <= links


@SOME
@given(worlds(), start, start)
def test_old_graph_plus_changes_is_the_new_graph(w, a, b):
    found = discover(w)
    old, new = graph_at(found, day(min(a, b))), graph_at(found, day(max(a, b)))
    c = compare(old, new)
    key = lambda e: (*e.key, e.status)  # noqa: E731
    rebuilt = ({key(e) for e in old.edges} - {key(e) for e in c.gone_edges}) | {key(e) for e in c.new_edges}
    assert rebuilt == {key(e) for e in new.edges}
    assert {n.id for n in old.nodes} | set(c.new_nodes) == {n.id for n in new.nodes}
    assert all(e.last_seen is None or e.last_seen <= new.at for e in new.edges)


name = st.one_of(who, st.text(max_size=12), st.sampled_from(["app:x", "data:new", "app:unknown", "human:h", ":", "agent:"]))
strange = st.builds(
    lambda t, kind, actor, target, action, ok, cred, trace, run: Event(
        "", day(t), "agent-tool-log", kind, actor, target, action, cred, trace, ok, frozenset({Perm(target, action)}), run),
    st.integers(0, 29), st.sampled_from(["access", "token.minted", "owner.changed", "agent.invoked", "never-heard-of"]),
    name, name, st.one_of(st.sampled_from(["read", "admin"]), st.text(max_size=8)), st.booleans(),
    st.one_of(st.none(), st.text(max_size=8)), st.one_of(st.none(), st.just("tr-1")), st.one_of(st.none(), st.text(max_size=8)))


@SOME
@given(st.lists(strange, max_size=12))
def test_no_log_line_can_stop_the_analysis(events):
    """Logs are written by others, perhaps by an attacker. One odd line must never blind the whole system."""
    a = Analysis(company([grant("agent:a")], [passes("d", "agent:a", "agent:b")], events=events), "strange", Config())
    for id in a.world.nodes:
        if a.world.nodes[id].is_identity:
            assert a.debt.of(id, NOW) >= 0
            assert ContainmentLab(a.world, id, a.cfg).recommend() is not None or not rehearse(a.world, id).targets
    assert a.world.nodes["agent:a"].registered
    graph_at(a.found, NOW - timedelta(days=5))


@SOME
@given(st.lists(st.dictionaries(st.text(max_size=5), st.one_of(st.integers(), st.text(max_size=5), st.none())),
                min_size=1, max_size=6), st.data())
def test_any_single_change_to_the_ledger_is_noticed(payloads, data):
    ledger = Ledger()
    for i, p in enumerate(payloads):
        ledger.append(p, f"2026-01-{i + 1:02}")
    assert ledger.verify()[0] and Ledger.loads(ledger.dumps()).verify()[0]
    i = data.draw(st.integers(0, len(payloads) - 1))
    old = ledger.entries[i]
    forged = data.draw(st.sampled_from([
        replace(old, payload={**old.payload, "added": 1}), replace(old, recorded_at="2025-01-01"),
        replace(old, seq=old.seq + 1), replace(old, previous="f" * 64), replace(old, hash="f" * 64)]))
    assert not Ledger([*ledger.entries[:i], forged, *ledger.entries[i + 1:]]).verify()[0]
    if len(payloads) > 1:
        assert i == len(payloads) - 1 or not Ledger([*ledger.entries[:i], *ledger.entries[i + 1:]]).verify()[0]
    assert isinstance(old, Entry)


@SOME
@given(worlds(), st.data())
def test_any_change_to_a_source_record_changes_the_hash_of_the_company(w, data):
    assume(w.grants or w.events or w.delegations)
    part = data.draw(st.sampled_from([p for p in ("grants", "events", "delegations") if getattr(w, p)]))
    records = list(getattr(w, part))
    i = data.draw(st.integers(0, len(records) - 1))
    field = {"grants": "principal", "events": "actor", "delegations": "parent"}[part]
    changed = replace(records[i], **{field: "agent:forged"})
    for other in ([*records[:i], changed, *records[i + 1:]], records[:i] + records[i + 1:], [*records, changed]):
        assert content_hash(replace(w, **{part: tuple(other)})) != content_hash(w)
