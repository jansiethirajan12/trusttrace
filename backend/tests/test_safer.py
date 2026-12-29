import pytest

from trusttrace.engine.change import ChangeLab
from trusttrace.engine.gates import assess
from trusttrace.engine.safer import find_safer


@pytest.fixture(scope="module")
def pairs(company):
    lab = ChangeLab(company[2].world)
    first = {p.id: assess(lab, p) for p in company[0].projects}
    return {id: (a, find_safer(lab, a)) for id, a in first.items()}


def test_refund_agent_becomes_ready_without_losing_its_job(pairs):
    before, safer = pairs["prj-refund-agent"]
    assert before.verdict == "not ready" and safer.assessment.verdict == "ready"
    assert not safer.assessment.impact.unworkable and not safer.assessment.impact.unapproved
    assert len(safer.tweaks) == 1 and "app:payments-core#read" in safer.tweaks[0].label


def test_migration_gets_safer_but_still_needs_a_person(pairs):
    before, safer = pairs["prj-cloud-settlement"]
    assert set(before.failed) - set(safer.assessment.failed) == {"approval", "existing-reach", "continuity"}
    # Who owns the sync job and whether to trust the vendor are decisions no search can make
    assert set(safer.assessment.failed) == {"ownership", "vendor"}
    assert safer.assessment.verdict == "not ready"


def test_good_changes_are_left_alone(pairs):
    assert pairs["prj-parcel-tracking"][1] is None
    assert pairs["prj-pipeline-cleanup"][1] is None  # above all, it must not suggest keeping the dangerous permission


def test_a_safer_version_is_never_worse(pairs):
    for before, safer in pairs.values():
        if safer:
            old, new = before.impact, safer.assessment.impact
            assert new.added - new.removed <= old.added - old.removed
            assert set(new.unworkable) <= set(old.unworkable)
            assert {w.name for w in new.broken} <= {w.name for w in old.broken}
            assert set(safer.assessment.failed) <= set(before.failed)
            for t in safer.tweaks:
                assert t.exposure_saved > 0 or t.unapproved_saved > 0 or t.work_kept
