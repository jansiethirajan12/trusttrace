from dataclasses import replace

import pytest

from trusttrace.domain import Change
from trusttrace.engine.change import ChangeLab
from trusttrace.engine.gates import DOCUMENTS, GATES, NEEDS_EVIDENCE, NOT_READY, READY, assess


@pytest.fixture(scope="module")
def results(company):
    lab = ChangeLab(company[2].world)
    return {p.id: assess(lab, p) for p in company[0].projects}


def test_verdicts_match_the_answer_key(company, results):
    truth = company[1]
    assert {id: a.verdict for id, a in results.items()} == truth.project_verdict
    assert {id: frozenset(a.failed) for id, a in results.items()} == truth.project_problems


def test_every_gate_explains_itself(results):
    for a in results.values():
        assert [g.id for g in a.gates] == list(GATES)
        for g in a.gates:
            assert bool(g.reasons) == (g.status in ("fail", "evidence missing")), (a.project.id, g.id)


def test_missing_document_is_named_and_providing_it_is_enough(company, results):
    lab, a = ChangeLab(company[2].world), results["prj-yard-planner"]
    missing = {(e.kind, e.about) for e in a.evidence if e.status == "missing"}
    assert missing == {("access-review", "ci:yard-release app:yard-planner#deploy")}
    assert assess(lab, replace(a.project, evidence=frozenset(missing))).verdict == READY


def test_paperwork_never_outweighs_facts(company, results):
    """Handing in every document must not turn a dangerous change into an acceptable one."""
    lab = ChangeLab(company[2].world)
    for id in ("prj-cloud-settlement", "prj-refund-agent"):
        a = results[id]
        papers = frozenset((e.kind, e.about) for e in a.evidence)
        after = assess(lab, replace(a.project, evidence=papers))
        assert after.verdict == NOT_READY and after.failed == a.failed


def test_vendor_without_review_is_held_back(company, results):
    good = results["prj-parcel-tracking"].project
    assert assess(ChangeLab(company[2].world), replace(good, evidence=frozenset())).verdict == NEEDS_EVIDENCE


def test_existing_problem_is_named_as_the_cause(results):
    gate = next(g for g in results["prj-cloud-settlement"].gates if g.id == "existing-reach")
    assert any("ci:build-08 holds app:secrets-hub#admin" in r for r in gate.reasons)


def test_change_that_cannot_do_its_own_job_fails(company, results):
    p = results["prj-parcel-tracking"].project
    useless = replace(p, change=replace(p.change, grants=()))
    assert assess(ChangeLab(company[2].world), useless).failed == ("continuity",)


def test_empty_project_is_ready(company, results):
    p = replace(results["prj-parcel-tracking"].project, change=Change())
    assert assess(ChangeLab(company[2].world), p).verdict == READY


def test_documents_belong_to_real_gates():
    assert set(DOCUMENTS.values()) <= set(GATES)
