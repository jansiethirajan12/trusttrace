"""Phase 2: breach rehearsal, containment, trust drift and trust debt, checked against second, naive calculations.

The numbers P2-... are those of docs/audits/phase-2/findings-register.md. Each of those tests failed before its fix.
"""

import json
from dataclasses import asdict, replace
from datetime import timedelta
from itertools import combinations, pairwise

import pytest
from hypothesis import given
from hypothesis import strategies as st

from audit.test_properties import SOME, can, worlds
from audit.worlds import ADMIN, NOW, READ, WRITE, approve, company, day, grant, passes, use
from trusttrace.api.analysis import Analysis
from trusttrace.config import Config
from trusttrace.domain import Credential, Dependency, Node, Perm, Step, Workflow
from trusttrace.engine.attack import RULES, attack_graph, compete, containment_points, rehearse
from trusttrace.engine.debt import DebtItem, TrustDebt, build_debt, dormant_credentials, risky_combinations
from trusttrace.engine.discovery import discover
from trusttrace.engine.drift import Signal, collect_signals, score_at
from trusttrace.engine.history import drift_history, timeline
from trusttrace.engine.remediation import ContainmentLab, Fix, apply_fix, borrowed_work, credentials_of, legitimate_work
from trusttrace.research.oracle import reachable_targets

A, B = "agent:a", "agent:b"
SECRET = Perm("data:d", "read")


def score(world, at):
    return score_at(collect_signals(discover(world)).get(A, []), day(at)).score


def with_data(world, *more: Node):
    data = Node("data:d", "data_asset", "d", day(0), data_class="restricted", criticality=5, owner="human:h")
    return replace(world, nodes={**world.nodes, **{n.id: n for n in (data, *more)}})


# Drift and debt remember what was solved

def test_p2_001_taking_a_permission_away_does_not_rewrite_the_past():
    w = company([grant(A, ADMIN, 0, 20)])
    assert score(w, 10) == score(company([grant(A, ADMIN)]), 10) > 0
    assert score(w, 20) == 0


def test_p2_001_a_late_approval_does_not_rewrite_the_past():
    w = company([grant(A, ADMIN)], approvals=[approve(A, ADMIN, start=20)])
    assert score(w, 10) > 0 == score(w, 20)


def test_p2_001_a_solved_problem_that_returns_is_two_events():
    w = company([grant(A, ADMIN, 0, 10), grant(A, ADMIN, 20)])
    events = timeline(collect_signals(discover(w))[A])
    assert [(s.start, s.solved) for s in events] == [(day(0), day(10)), (day(20), None)]


def test_p2_001_an_ownership_change_approved_late_was_still_a_problem():
    change = use("human:h", at=2)
    change = replace(change, type="owner.changed", target=A, action="take-ownership")
    late = company(events=[change], approvals=[approve(A, READ, start=20)])
    (s,) = [s for s in collect_signals(discover(late))[A] if s.kind == "ungoverned-owner-change"]
    assert (s.start, s.solved) == (day(2), day(20))
    in_time = company(events=[change], approvals=[approve(A, READ, start=5)])
    assert A not in collect_signals(discover(in_time))


def test_p2_001_solved_debt_costs_nothing_afterwards_but_stays_in_the_history():
    found = discover(company([grant(A, ADMIN, 0, 20)]))
    debt = build_debt(found, collect_signals(found))
    assert debt.total(day(10)) > 0 == debt.total(day(20)) == debt.total(NOW)
    assert debt.payoffs(NOW) == [] and debt.by_kind(NOW) == {}
    assert list(debt.by_kind(day(10))) == ["excess-permission"]


@SOME
@given(worlds(), st.lists(st.tuples(st.sampled_from([A, B]), st.sampled_from([READ, WRITE, ADMIN]), st.integers(0, 20),
                                    st.integers(1, 15)), max_size=3))
def test_authority_drift_agrees_with_asking_every_single_day(w, limited):
    """The engine looks only at days on which something changed. Here every half day is asked instead."""
    extra = tuple(replace(approve(a, p, start=s), id=f"q{i}", expires_at=day(s + n)) for i, (a, p, s, n) in enumerate(limited))
    found = discover(replace(w, approvals=w.approvals + extra))
    w, signals = found.world, collect_signals(found)
    human = [a for a in w.approvals if a.approver != a.subject]
    for half in range(0, 61, 3):
        at = day(half / 2)
        for a in "abcde":
            who = f"agent:{a}"
            reported = {s.key for s in signals.get(who, []) if s.dimension in ("permission", "delegation") and s.active(at)}
            expected = {str(p) for p in (READ, WRITE, ADMIN) if can(w, who, p, at) and not any(
                k.subject == who and p in k.scope and k.granted_at <= at and (not k.expires_at or at < k.expires_at)
                for k in human)}
            assert reported == expected, (who, half / 2)


def test_p2_002_a_refused_login_is_not_use():
    old = Credential("k", A, day(0), expires_at=day(5))
    refused = company(events=[use(A, at=9, success=False, credential="k")], credentials=(old,))
    accepted = company(events=[use(A, at=9, credential="k")], credentials=(old,))
    kinds = [{s.kind for s in collect_signals(discover(w)).get(A, [])} for w in (refused, accepted)]
    assert "expired-credential" not in kinds[0] and "expired-credential" in kinds[1]


def test_trust_debt_is_the_formula_that_is_written_down():
    """Points, growing by 5% every month for at most 24 months, and a quarter more for every further kind of problem."""
    t = NOW
    items = [DebtItem("x", "no-owner", "1", 6, t - timedelta(days=60), "", ()),
             DebtItem("x", "expired-credential", "2", 6, t - timedelta(days=3000), "", ()),
             DebtItem("x", "no-owner", "3", 6, t - timedelta(days=60), "", (), closed=t)]
    assert TrustDebt(items).of("x", t) == pytest.approx((6 * 1.05**2 + 6 * 1.05**24) * 1.25, abs=0.1)


# Rehearsal

@st.composite
def attackable(draw):
    """Small companies with everything an attack can use: stored secrets, accounts that run things, services, end dates."""
    base = draw(worlds())
    maybe = lambda *x: draw(st.sampled_from([None, *x]))  # noqa: E731
    y = Node("app:y", "application", "y", day(0), criticality=4, owner="human:h", runs_as=maybe("agent:c", "agent:d"))
    x = replace(base.nodes["app:x"], runs_as=maybe("agent:b", "agent:e"))
    services = [Node(f"service:{i}", "business_service", str(i), day(0), criticality=draw(st.integers(3, 5))) for i in (1, 2)]
    w = with_data(base, x, y, *services)
    more = [grant(draw(st.sampled_from([f"agent:{a}" for a in "abcde"])),
                  draw(st.sampled_from([SECRET, Perm("app:y", "admin"), Perm("app:y", "write")])), id=f"m{i}")
            for i in range(draw(st.integers(0, 4)))]
    secrets = tuple(Credential(f"k{i}", f"agent:{draw(st.sampled_from('abcde'))}", day(0), maybe(day(5), day(40)),
                               maybe("app:x", "app:y")) for i in range(draw(st.integers(0, 3))))
    links = draw(st.sets(st.sampled_from([("service:1", "app:x"), ("service:2", "app:y"), ("app:y", "app:x"),
                                          ("app:x", "app:y"), ("service:2", "service:1"), ("app:x", "data:d")])))
    late = tuple(replace(use(c.subject, at=20, credential=c.id, success=draw(st.booleans())), id=f"late-{c.id}")
                 for c in secrets if draw(st.booleans()))
    events = tuple(sorted((*w.events, *late), key=lambda e: e.ts))
    return replace(w, grants=w.grants + tuple(more), credentials=secrets, events=events,
                   dependencies=tuple(Dependency(a, b, day(0)) for a, b in sorted(links)))


@SOME
@given(attackable())
def test_reach_agrees_with_the_second_program(w):
    w = discover(w).world
    for a in "abcde":
        assert set(rehearse(w, f"agent:{a}").targets) == reachable_targets(w, f"agent:{a}")


def test_the_second_program_sees_a_gift_that_comes_back_to_the_giver():
    """b hands a something that b never had. a passes it back to b, and b to c. So c really holds it."""
    w = company([], [passes("d0", A, B), passes("d1", B, "agent:c"), passes("d2", B, A, READ, WRITE)])
    shop = Node("service:shop", "business_service", "shop", day(0), criticality=5)
    w = replace(with_data(w, shop), dependencies=(Dependency("service:shop", "app:x", day(0)),))
    w = discover(w).world
    for who in (A, B, "agent:c"):
        assert set(rehearse(w, who).targets) == reachable_targets(w, who) == {"service:shop"}


def walk(graph, start, closed=None):
    """Plain search, without the library's algorithms."""
    seen, todo = set(), [start]
    while todo:
        here = todo.pop()
        if here not in seen and here != closed:
            seen.add(here)
            todo += graph.successors(here)
    return seen


@SOME
@given(attackable())
def test_containment_points_are_exactly_the_positions_whose_loss_protects_something(w):
    w = discover(w).world
    g, start = attack_graph(w), f"{A}|control"
    if start not in g:
        return assert_nothing(containment_points(w, A))
    result, points = rehearse(w, A), {p.state: set(p.protects) for p in containment_points(w, A)}
    state_of = {t: f"{t}|disrupted" if t.startswith("service:") else f"{t}|read" for t in result.targets}
    for closed in walk(g, start) - {start}:
        left = walk(g, start, closed)
        lost = {t for t, s in state_of.items() if s not in left and s != closed}
        assert points.get(closed, set()) == lost


def assert_nothing(x):
    assert not x


@SOME
@given(attackable(), st.sampled_from(sorted(RULES)))
def test_an_attacker_with_fewer_tricks_never_reaches_more(w, rule):
    w = discover(w).world
    without = rehearse(w, A, Config(attack_rules_off=(rule,)))
    assert set(without.targets) <= set(rehearse(w, A).targets)
    assert all(rule not in p.rules for p in without.paths)


@SOME
@given(attackable())
def test_every_route_is_made_of_real_steps_and_the_chosen_ones_are_the_best(w):
    w = discover(w).world
    g, r = attack_graph(w), rehearse(w, A)
    for p in r.paths:
        assert p.states[0] == f"{A}|control" and len(set(p.states)) == len(p.states)
        assert [g[a][b]["rule"] for a, b in pairwise(p.states)] == list(p.rules)
    assert {p.target for p in r.paths} == set(r.targets)
    best = compete(w, r)
    if r.paths:
        assert len(best["shortest"].nodes) == min(len(p.nodes) for p in r.paths)
        assert r.targets[best["highest impact"].target] == max(r.targets.values())


@SOME
@given(attackable())
def test_no_fix_ever_gives_the_attacker_more_and_the_numbers_add_up(w):
    lab = ContainmentLab(discover(w).world, A)
    for o in lab.rank():
        assert set(o.still_exposed) <= set(lab.before.targets)
        assert set(o.now_safe) == set(lab.before.targets) - set(o.still_exposed)
        assert o.exposure_after <= o.exposure_before and o.paths_after <= o.paths_before


def test_p2_003_an_expired_stored_secret_is_a_way_in_only_if_it_was_still_accepted():
    secret = Credential("k", B, day(0), expires_at=day(5), stored_in="app:x")
    w = with_data(company([grant(A, ADMIN), grant(B, SECRET)], credentials=(secret,)))
    assert not rehearse(w, A).targets
    accepted = replace(w, events=(replace(use(B, at=9, credential="k"), id="ev-1"),))
    assert "data:d" in rehearse(accepted, A).targets


def test_p2_004_only_replacing_the_stolen_credential_helps():
    pair = (Credential("one", A, day(0)), Credential("two", A, day(0)))
    lab = ContainmentLab(with_data(company([grant(A, SECRET)], credentials=pair)), A, stolen="one")
    assert lab.test(Fix("rotate-credential", A, ref="two")).reduction == 0
    assert lab.test(Fix("rotate-credential", A, ref="one")).reduction == 1
    assert lab.recommend().fixes == (Fix("rotate-credential", A, ref="one"),)


def test_p2_004_a_credential_of_somebody_else_cannot_be_the_stolen_one():
    w = company([grant(A)], credentials=(Credential("k", B, day(0)),))
    with pytest.raises(ValueError):
        ContainmentLab(w, A, stolen="k")


def test_p2_004_an_expired_credential_that_nobody_accepts_opens_nothing():
    w = with_data(company([grant(A, SECRET)], credentials=(Credential("k", A, day(0), expires_at=day(5)),)))
    assert ContainmentLab(w, A, stolen="k").before.exposure == 0


def test_p2_005_replacing_a_shared_credential_stops_the_one_who_borrows_it():
    borrowed = [use(B, at=t, credential="k") for t in (3, 5, 7, 9)]
    w = company([grant(A), grant(B)], events=borrowed, credentials=(Credential("k", A, day(0)),))
    (work,) = ContainmentLab(w, A).test(Fix("rotate-credential", A, ref="k")).broken
    assert B in work.name
    rarely = replace(w, events=w.events[:3])
    assert not ContainmentLab(rarely, A).test(Fix("rotate-credential", A, ref="k")).broken


def test_p2_006_routes_before_and_after_are_counted_alike():
    w = replace(with_data(company([grant(A, SECRET)])), gated=frozenset({(A, SECRET)}))
    o = ContainmentLab(w, A).test(Fix("rotate-credential", A, ref="nothing"))
    assert o.paths_before == o.paths_after == 0


@SOME
@given(attackable())
def test_p2_007_a_limit_on_routes_never_hides_a_target_a_shortest_route_or_a_fix(w):
    w, tight = discover(w).world, Config(max_paths=1)
    full, short = rehearse(w, A), rehearse(w, A, tight)
    assert {p.target for p in short.paths} == set(short.targets) == set(full.targets)
    assert short.truncated or short.paths == full.paths
    assert ContainmentLab(w, A, tight).candidates() == ContainmentLab(w, A).candidates()


def test_p2_008_two_routes_that_must_both_be_closed_are_closed_without_stopping_work():
    """Closing one of them achieves nothing, so a search that adds one helpful fix at a time never starts."""
    w = with_data(company([grant(A, SECRET), grant(A), grant(B, SECRET)], [passes("d", A, B, READ)]))
    w = replace(w, workflows=(Workflow("wf", "Daily report", "app:x", (Step(A, READ), Step(B, READ))),))
    best = ContainmentLab(w, A).recommend()
    assert best.safe and best.exposure_after == 0 and len(best.fixes) == 2


@SOME
@given(attackable(), st.lists(st.builds(Step, st.sampled_from([A, B, "agent:c"]), st.sampled_from([READ, WRITE, SECRET])),
                              max_size=3))
def test_p2_008_no_harmless_answer_is_overlooked_when_one_or_two_changes_would_do(w, steps):
    w = replace(discover(w).world, workflows=(Workflow("wf", "Work", "app:x", tuple(steps)),))
    lab = ContainmentLab(w, A)
    if not lab.before.targets:
        return assert_nothing(lab.recommend())
    fixes = [f for f in lab.candidates() if f.kind in ("revoke-permission", "remove-delegation", "disable-identity")]
    tries = [lab.test(*c) for n in (1, 2) for c in combinations(fixes, n)] if len(fixes) <= 12 else []
    best = lab.recommend()
    if any(t.safe and t.reduction >= 0.5 for t in tries):
        assert best.safe and best.reduction >= 0.5 and len(best.fixes) <= Config().max_changes


def test_a_fix_names_the_business_service_that_would_suffer():
    shop = Node("service:shop", "business_service", "shop", day(0), criticality=5)
    w = with_data(company([grant(A, SECRET)]), shop)
    w = replace(w, workflows=(Workflow("wf", "Daily report", "service:shop", (Step(A, SECRET),)),))
    o = ContainmentLab(w, A).test(Fix("disable-identity", A))
    assert o.services == ("service:shop",) and o.disruption == 5 and not o.safe


def test_downstream_follows_dependencies_from_what_can_be_changed_not_from_what_can_be_read():
    y, shop = Node("app:y", "application", "y", day(0)), Node("service:s", "business_service", "s", day(0), criticality=2)
    links = tuple(Dependency(a, b, day(0)) for a, b in (("app:y", "app:x"), ("service:s", "app:y"), ("app:x", "service:s")))
    w = replace(with_data(company([grant(A, WRITE)]), y, shop), dependencies=links)
    assert rehearse(w, A).downstream == (("app:y", 1), ("service:s", 2))
    assert rehearse(replace(w, grants=(grant(A, READ),)), A).downstream == ()


def test_the_settings_can_be_stored_next_to_the_results_they_produced():
    assert json.loads(json.dumps(asdict(Config())))["attack_rules_off"] == []


def test_unknown_attack_rules_are_refused():
    with pytest.raises(ValueError):
        rehearse(company([grant(A)]), A, Config(attack_rules_off=("magic",)))


def test_instructing_an_agent_passes_control_along():
    w = with_data(company([grant(B, SECRET)], [passes("d", A, B, READ)]))
    assert rehearse(w, A).identities == (B,) and "data:d" in rehearse(w, A).targets
    assert not rehearse(w, A, Config(attack_rules_off=("instruct-agent",))).targets


# Exact values. The mutation run showed that nobody would have noticed changes to these

def test_only_its_own_accepted_use_keeps_an_expired_secret_alive():
    secret = Credential("k", B, day(0), expires_at=day(5), stored_in="app:x")
    other = Credential("else", B, day(0))
    base = with_data(company([grant(A, ADMIN), grant(B, SECRET)], credentials=(secret, other)))
    for event in (use(B, at=9, credential="else"), use(B, at=9, credential="k", success=False), use(B, at=4, credential="k")):
        assert not rehearse(replace(base, events=(replace(event, id="ev-1"),)), A).targets
    at_the_very_end = replace(base, now=day(5), credentials=(secret,))
    assert not rehearse(at_the_very_end, A).targets


def test_credentials_only_the_logs_know_count_and_those_of_others_do_not():
    w = company([grant(A)], events=[use(A, credential="found"), use(A, credential="b1"), use(B, credential="b2"), use(A)],
                credentials=(Credential("b1", B, day(0)), Credential("a1", A, day(0))))
    assert credentials_of(w, A) == {"a1", "found"}


def test_several_restrictions_add_up():
    w = company([grant(A), grant(B)])
    for f in (Fix("revoke-permission", A, READ), Fix("time-limit", B, READ), Fix("restrict-tool", "agent:c", ref="app:x")):
        w = apply_fix(w, f)
    assert {(A, READ), (B, READ), ("agent:c", ADMIN)} <= w.denied and len(w.denied) == 6
    w = apply_fix(apply_fix(w, Fix("disable-identity", A)), Fix("disable-identity", B))
    assert w.disabled == {A, B}


def test_refused_attempts_and_other_records_are_not_legitimate_work():
    days = (3, 5, 7, 9)
    refused = [use(A, at=t, success=False) for t in days]
    other = [replace(use(B, at=t), type="tool.listed") for t in days]
    assert legitimate_work(company([grant(A), grant(B)], events=refused + other), Config()) == []
    borrowed = [replace(e, credential="k") for e in refused + other]
    assert borrowed_work(company(events=borrowed, credentials=(Credential("k", "agent:c", day(0)),)), Config()) == {}


def test_a_cut_list_of_routes_says_so_everywhere():
    w = with_data(company([grant(A, SECRET), grant(B, SECRET)], [passes("d", A, B, READ)]))
    exact, cut = Config(max_paths=2), Config(max_paths=1)
    assert len(rehearse(w, A, exact).paths) == 2 and not rehearse(w, A, exact).truncated
    assert rehearse(w, A, cut).truncated
    fix = Fix("revoke-permission", B, SECRET)
    assert ContainmentLab(w, A, cut).test(fix).counts_are_minimum
    assert not ContainmentLab(w, A, exact).test(fix).counts_are_minimum
    far = rehearse(with_data(company([grant(B, ADMIN), grant("agent:c", SECRET)], [passes("d", A, B, READ)],
                                     credentials=(Credential("k", "agent:c", day(0), stored_in="app:x"),))), A,
                   Config(max_path_steps=2))
    assert far.truncated and [p.target for p in far.paths] == ["data:d"]


def test_a_fix_that_removes_exactly_half_is_enough():
    shop = Node("service:shop", "business_service", "shop", day(0), criticality=5)
    w = with_data(company([grant(A, SECRET), grant(A, WRITE)]), shop)
    w = replace(w, dependencies=(Dependency("service:shop", "app:x", day(0)),), workflows=(
        Workflow("wf", "Selling", "service:shop", (Step(A, WRITE),)),))
    best = ContainmentLab(w, A).recommend()
    assert best.safe and best.reduction == 0.5
    assert ContainmentLab(replace(w, workflows=(*w.workflows, Workflow("w2", "Reading", "service:shop", (Step(A, SECRET),)))),
                          A).recommend().safe is False


def test_pattern_and_alert_start_exactly_on_the_line():
    def history(*signals):
        return drift_history("x", [Signal("x", d, "test", k, a, s, None, "", ("ev",)) for d, k, a, s in signals],
                             day(0), day(28), Config(drift_alert=30, drift_sudden_step=20))
    half = 20  # exactly half of the maximum of 0.6: a score of 30
    assert history(("permission", "a", half, day(0))).pattern == "standing"
    late = history(("permission", "a", half, day(8)))
    assert late.pattern == "sudden" and late.first_alert == day(14) and late.now.score == 30
    assert not late.combined_only
    both = history(("ownership", "o", 0.8, day(1)), ("lifecycle", "l", 0.8, day(1)))
    assert both.now.score >= 30 > max(both.now.parts.values()) and both.combined_only


def test_owner_problems_weigh_one_and_cite_the_first_action():
    w = company(events=[use(B, at=1), use(A, at=2), use(A, at=3)])
    w = replace(w, nodes={**w.nodes, A: replace(w.nodes[A], owner=None)})
    (s,) = [s for s in collect_signals(discover(w))[A] if s.kind == "no-owner"]
    assert s.amount == 1 and s.evidence == ("ev-2",)
    change = replace(use("human:h", at=2), type="owner.changed", target=A, action="take-ownership")
    on_the_last_day = company(events=[change], approvals=[approve(A, READ, start=16)])
    assert A not in collect_signals(discover(on_the_last_day))


def test_late_use_weighs_one_and_shows_five_examples():
    events = [use(A, at=10 + i, credential="k") for i in range(7)]
    w = company([grant(A)], approvals=[approve(A, READ)], events=events,
                credentials=(Credential("k", A, day(0), expires_at=day(5)),))
    (s,) = collect_signals(discover(w))[A]
    assert (s.kind, s.amount, len(s.evidence)) == ("expired-credential", 1, 5)


def test_sums_of_debt_are_rounded_to_one_place():
    debt = TrustDebt([DebtItem("x", "no-owner", "1", 1.26, NOW, "", ())])
    assert debt.by_kind(NOW) == {"no-owner": 1.3} and debt.payoffs(NOW)[0].saves == 1.3


def test_a_credential_is_dormant_only_after_more_than_sixty_days():
    w = company(events=[use(A, at=-30, credential="k")], credentials=(Credential("k", A, day(-90)),))
    assert dormant_credentials(w, Config()) == []
    assert len(dormant_credentials(replace(w, now=NOW + timedelta(days=1)), Config())) == 1


def test_only_accepted_actions_of_the_account_itself_after_retirement_make_it_orphaned():
    def signals(*events):
        w = company(events=events)
        old = replace(w.nodes["app:x"], runs_as=B, retired_at=day(10))
        found = discover(replace(w, nodes={**w.nodes, "app:x": old}))
        return [s for s in collect_signals(found).get(B, []) if s.kind == "orphaned-account"]
    assert signals(use(A, at=20), use(B, at=5), use(B, at=10), use(B, at=20, success=False)) == []
    (s,) = signals(*(use(B, at=11 + i) for i in range(7)))
    assert (s.start, s.amount, len(s.evidence)) == (day(10), 1, 5)


def test_unwritten_work_counts_from_the_fourth_day_on():
    three, four = ([use(A, at=t) for t in range(1, n + 1)] for n in (3, 4))
    assert legitimate_work(company(events=three), Config()) == []
    (work,) = legitimate_work(company(events=four), Config())
    assert not work.documented and work.cost == 2.5 and work.needs == {(A, READ)}


def test_fixes_upstream_and_its_own_credentials_are_offered_but_not_those_of_others():
    w = with_data(company([grant(B, SECRET)], [passes("d", B, A, SECRET)],
                          events=[use(A, credential="mine"), use(B, credential="theirs")]))
    offered = ContainmentLab(w, A).candidates()
    assert Fix("remove-delegation", ref="d") in offered and Fix("revoke-permission", B, SECRET) in offered
    assert {f.ref for f in offered if f.kind == "rotate-credential"} == {"mine"}


def test_two_minor_permissions_combine_and_what_was_approved_is_not_counted():
    """Deploying to y gives control of c, who holds a stored secret of nobody. Reading and writing alone give less."""
    y = Node("app:y", "application", "y", day(0), criticality=1, owner="human:h", runs_as="agent:c")
    z = Node("data:z", "data_asset", "z", day(0), criticality=1, data_class="confidential", owner="human:h")
    readable = Perm("data:z", "read")
    w = with_data(company([grant(A, SECRET), grant(A, readable), grant(A, Perm("app:y", "admin")), grant("agent:c", SECRET)],
                          approvals=[approve(A, SECRET)]), y, z)
    found, loose = discover(w), Config(low_severity=100)
    debt = build_debt(found, collect_signals(found))
    assert risky_combinations(found.world, debt, loose) == []  # c only leads to what a may read anyway
    w = replace(w, grants=w.grants[1:])
    found = discover(w)
    debt = build_debt(found, collect_signals(found))
    (c,) = risky_combinations(found.world, debt, loose)
    assert (c.identity, c.worst_alone, c.together, len(c.items)) == (A, 5, 8, 2)


def test_three_changes_are_allowed_and_four_are_not():
    def lab(helpers):
        grants = [grant(A), grant(A, SECRET), *(grant(f"agent:{h}", SECRET) for h in helpers)]
        w = with_data(company(grants, [passes(f"d{h}", A, f"agent:{h}", READ) for h in helpers]))
        steps = [Step(f"agent:{x}", READ) for x in "a" + helpers]
        return ContainmentLab(replace(w, workflows=(Workflow("wf", "Report", "app:x", tuple(steps)),)), A).recommend()
    assert lab("bc").safe and len(lab("bc").fixes) == 3
    assert not lab("bcd").safe


def test_an_approval_that_ran_out_is_named_as_such_from_that_very_day():
    limited = replace(approve(A, READ), expires_at=day(12))
    (s,) = collect_signals(discover(company([grant(A)], approvals=[limited])))[A]
    assert (s.kind, s.start, s.solved) == ("expired-approval", day(12), None)


@pytest.mark.parametrize("resource, action", [("app:x", "|"), ("app:x", "a|read"), ("app:n|admin", "read"), ("|", "|")])
def test_p2_009_the_engines_own_separator_in_a_name_stops_nothing(resource, action):
    w = with_data(company([grant(A, SECRET)], events=[use(A, Perm(resource, action))]))
    a = Analysis(w, "odd", Config())
    lab = ContainmentLab(a.world, A)
    assert rehearse(a.world, A).targets == {"data:d": 5} and lab.recommend() is not None
    assert compete(a.world, lab.before) and containment_points(a.world, A) == []  # the data is held directly


def test_p2_009_a_log_line_cannot_pretend_that_an_account_was_taken_over():
    """"control" and "disrupted" are words of the engine. As the name of a permission they mean nothing special."""
    shop = Node("service:shop", "business_service", "shop", day(0), criticality=5)
    w = with_data(company([grant(B, SECRET)], events=[
        use(A, Perm(B, "control")), use(A, Perm("service:shop", "disrupted"))]), shop)
    r = rehearse(discover(w).world, A)
    assert r.identities == () and r.targets == {}
