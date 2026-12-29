from itertools import pairwise

from trusttrace.domain import Perm
from trusttrace.engine.attack import attack_graph, compete, rehearse
from trusttrace.engine.remediation import ContainmentLab, Fix, apply_fix

AGENT, ADMIN = "agent:ledger-sweeper", Perm("app:payments-core", "admin")


def test_agent_reaches_customer_data_indirectly(lab):
    assert "data:customer-ledger" in lab.before.targets
    assert "data:customer-ledger" in lab.before.indirect
    assert "data:customer-ledger" not in lab.before.direct


def test_every_path_step_is_a_real_edge(company, lab):
    g = attack_graph(company[2].world)
    assert lab.before.paths
    for p in lab.before.paths:
        assert all(g.has_edge(a, b) for a, b in pairwise(p.states))


def test_simulation_never_changes_the_original(company):
    world = company[2].world
    before = rehearse(world, AGENT)
    for f in ContainmentLab(world, AGENT).candidates():
        apply_fix(world, f)
    assert rehearse(world, AGENT) == before


def test_every_fix_type_is_offered(lab):
    assert {f.kind for f in lab.candidates()} == {
        "revoke-permission", "require-approval", "time-limit", "restrict-tool", "disable-identity",
        "remove-delegation", "rotate-credential"}


def test_disabling_contains_everything_but_breaks_the_nightly_job(lab):
    o = lab.test(Fix("disable-identity", AGENT))
    assert o.reduction == 1 and o.broken


def test_recommendation_is_effective_and_breaks_nothing(lab):
    best = lab.recommend()
    assert best.safe and best.reduction >= 0.5 and len(best.fixes) == 1
    assert best.still_exposed  # the remaining risk is reported, not hidden


def test_no_single_safe_fix_beats_the_recommendation(lab):
    best = lab.recommend()
    assert all(o.reduction <= best.reduction for o in lab.rank() if o.safe)


def test_rotation_only_helps_against_a_stolen_credential(company):
    world = company[2].world
    rotate = Fix("rotate-credential", AGENT, ref="cred:ledger-sweeper")
    assert ContainmentLab(world, AGENT).test(rotate).reduction == 0
    assert ContainmentLab(world, AGENT, stolen="cred:ledger-sweeper").test(rotate).reduction == 1


def test_unsafe_recommendation_says_so(company):
    best = ContainmentLab(company[2].world, "agent:ops-orchestrator").recommend()
    assert best is not None and not best.safe


def test_vendor_path_is_recognised(company):
    world = company[2].world
    paths = compete(world, rehearse(world, "int:courierlink-sync"))
    assert paths["through a third party"] is not None
