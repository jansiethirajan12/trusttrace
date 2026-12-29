from datetime import timedelta
from pathlib import Path

import pytest

import trusttrace.research
from trusttrace.engine.attack import rehearse
from trusttrace.engine.authority import authority_inflation, effective_authority, trace_lineage
from trusttrace.engine.discovery import discover
from trusttrace.research import protocol
from trusttrace.research.datasets import as_of, make_case
from trusttrace.research.oracle import reachable_targets
from trusttrace.synth.generator import START

SEEDS = protocol.CALIBRATION_SEEDS[:3]


@pytest.fixture(scope="module", params=SEEDS)
def case(request):
    return make_case("random", request.param)


def test_no_company_is_used_for_both_calibration_and_measuring():
    assert not set(protocol.CALIBRATION_SEEDS) & set(protocol.TEST_SEEDS)


def test_the_same_seed_gives_the_same_case():
    assert make_case("damaged", 1001) == make_case("damaged", 1001)
    assert make_case("random", 1001) != make_case("random", 1002)


def test_the_answers_fit_the_records(case):
    """With complete records, 'inflated' must mean exactly: holds something nobody approved."""
    world, truth = discover(case.reality).world, case.truth
    a = effective_authority(world)
    assert {i for i in a if authority_inflation(world, i, a).share > 0} == truth.inflated
    assert all(trace_lineage(world, who, perm, a).chain == chain for (who, perm), chain in truth.lineage.items())
    actors = {e.actor for e in case.reality.events}
    assert actors - case.reality.nodes.keys() == truth.unregistered
    assert case.gradual <= truth.drift_onset.keys()


def test_damage_only_removes_information():
    whole, damaged = make_case("random", 1001), make_case("damaged", 1001)
    assert damaged.reality == whole.reality and damaged.truth == whole.truth
    assert set(damaged.seen.approvals) < set(whole.seen.approvals)
    assert {e.id for e in damaged.seen.events} < {e.id for e in whole.seen.events}
    lost = 1 - len(damaged.seen.events) / len(whole.seen.events)
    assert abs(lost - protocol.LOST_EVENTS) < 0.03


def test_a_review_never_sees_its_future(case):
    day = START + timedelta(days=70)
    past = as_of(case.seen, day)
    assert past.now == day and past.events
    dates = [e.ts for e in past.events] + [g.granted_at for g in past.grants] + [a.granted_at for a in past.approvals]
    dates += [d.created_at for d in past.delegations] + [n.created_at for n in past.nodes.values()]
    assert max(dates) <= day
    assert not any(n.retired_at and n.retired_at > day for n in past.nodes.values())
    assert past.nodes["app:legacy-billing"].status == "active"  # it was retired only later


def test_two_separate_programs_agree_on_what_is_reachable(case):
    world = discover(case.reality).world
    for n in world.nodes.values():
        if n.is_identity:
            assert set(rehearse(world, n.id, with_paths=False).targets) == reachable_targets(world, n.id), n.id


def test_the_second_program_shares_no_code_with_the_engine():
    text = (Path(trusttrace.research.__file__).parent / "oracle.py").read_text(encoding="utf-8")
    assert "from ..engine" not in text and "import trusttrace" not in text
