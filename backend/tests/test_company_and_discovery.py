from collections import Counter
from pathlib import Path

import trusttrace.engine
from trusttrace.engine.discovery import discover
from trusttrace.synth.generator import generate


def test_company_meets_the_brief(company):
    world, _, _ = company
    types = Counter(n.type for n in world.nodes.values())
    assert types["human"] >= 40
    assert types["service_account"] + types["cloud_workload"] >= 50
    assert types["ai_agent"] + types["sub_agent"] >= 15
    assert len(world.delegations) >= 10
    assert types["application"] >= 20 and types["data_asset"] >= 10
    assert types["business_service"] >= 8 and types["vendor"] >= 5
    assert len(world.grants) >= 100 and len(world.events) >= 500


def test_same_seed_gives_same_company():
    assert generate(3) == generate(3)
    assert generate(3) != generate(4)


def test_engines_never_mention_the_answer_key():
    for file in Path(trusttrace.engine.__file__).parent.glob("*.py"):
        text = file.read_text(encoding="utf-8")
        assert "GroundTruth" not in text and "synth" not in text, file.name


def test_unregistered_identities_are_found_exactly(company):
    _, truth, found = company
    assert {i.subject for i in found.issues if i.rule == "unregistered-identity"} == truth.unregistered


def test_every_relationship_carries_its_evidence(company):
    world, _, found = company
    known = {e.id for e in world.events}
    for r in found.relationships:
        assert r.evidence and set(r.evidence) <= known
        assert r.explanation and r.first_seen <= r.last_seen
        assert r.status in ("observed", "inferred")
        if r.status == "inferred":
            assert r.confidence < 1


def test_the_schedule_decoy_is_never_called_a_fact(company):
    """Two jobs sharing a schedule do fool the timing check. That must stay visible as low confidence."""
    _, truth, found = company
    wrong = [r for r in found.hidden if (r.source, r.target) not in truth.hidden_links]
    assert all(r.status == "inferred" and r.confidence <= 0.75 for r in wrong)


def test_inferred_links_grant_no_permissions(company):
    _, _, found = company
    links = {(r.source, r.target) for r in found.hidden if r.status == "inferred"}
    assert links and not links & {(d.parent, d.child) for d in found.world.delegations}


def test_losing_trace_ids_loses_evidence():
    world, truth = generate(7, trace_loss=1.0)
    found = discover(world, use_timing=False)
    assert len({(r.source, r.target) for r in found.hidden} & truth.hidden_links) < len(truth.hidden_links)
