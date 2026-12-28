"""The API must say exactly what the engines say. These tests compare the two."""

import pytest

from trusttrace.config import Config
from trusttrace.engine.authority import authority_inflation, effective_authority
from trusttrace.engine.debt import build_debt
from trusttrace.engine.discovery import discover
from trusttrace.engine.drift import collect_signals
from trusttrace.synth.generator import generate

AGENT, ADMIN = "agent:ledger-sweeper", {"resource": "app:payments-core", "action": "admin"}


@pytest.fixture(scope="module")
def found():
    return discover(generate(7)[0])


def test_empty_database_explains_what_to_do(api):
    answer = api.viewer.get("/overview")
    assert answer.status_code == 503 and "manage seed" in answer.json()["detail"]


def test_overview_matches_the_engines(running, found):
    seen = running.viewer.get("/overview").json()
    debt = build_debt(found, collect_signals(found, Config()))
    assert seen["trust_debt"] == debt.total(found.world.now)
    assert seen["unregistered"] == sum(n.is_identity and not n.registered for n in found.world.nodes.values()) > 0
    assert seen["hidden_links"] == len(found.hidden)


def test_graph_is_complete_and_labels_guesses(running, found):
    graph = running.viewer.get("/graph").json()
    ids = {n["id"] for n in graph["nodes"]}
    assert ids == set(found.world.nodes)
    assert all({e["source"], e["target"]} <= ids for e in graph["edges"])
    for e in graph["edges"]:
        assert (e["kind"] == "possible_link") == (e["status"] == "inferred")
    assert {"declared", "observed", "inferred"} == {e["status"] for e in graph["edges"]}


def test_identity_numbers_match_the_engines(running, found):
    rows = {r["id"]: r for r in running.viewer.get("/identities").json()}
    authority = effective_authority(found.world)
    for id, perms in authority.items():
        assert rows[id]["permissions"] == len(perms)
        assert rows[id]["unapproved_share"] == round(authority_inflation(found.world, id, authority).share, 3)


def test_authority_and_lineage_of_the_forgotten_agent(running):
    dna = running.viewer.get(f"/identities/{AGENT}/authority").json()
    assert dna["unapproved_share"] == 1 and not any(p["approved"] for p in dna["permissions"])
    line = running.viewer.get(f"/identities/{AGENT}/lineage", params=ADMIN).json()
    assert line["chain"][-1]["identity"] == AGENT and line["approval_lost_at"]


def test_drift_history_ends_at_the_current_score(running):
    d = running.viewer.get("/identities/wl:batch-runner-03/drift").json()
    assert d["pattern"] == "gradual" and d["history"][-1]["score"] == d["score"] >= d["alert_line"]


def test_every_evidence_id_can_be_opened(running):
    get = running.viewer.get
    ids = {x for i in get("/issues").json() for x in i["evidence"]}
    ids |= {x for e in get("/graph").json()["edges"] for x in e["evidence"][:3]}
    ids |= {x for p in get("/debt").json()["fix_first"] for x in p["evidence"][:3]}
    missing = [x for x in sorted(ids) if get(f"/evidence/{x}").status_code != 200]
    assert ids and missing == []


@pytest.mark.parametrize("path", ["/identities/agent:nobody", "/identities/app:payments-core/drift", "/evidence/none",
                                  "/identities/human:nobody/lineage?resource=x&action=read"])
def test_unknown_things_are_404(running, path):
    assert running.viewer.get(path).status_code == 404


def test_nothing_leaks_the_answer_key():
    """The API may use the synthetic company only through the database, never the ground truth."""
    from pathlib import Path

    import trusttrace.api as package
    for file in Path(package.__file__).parent.glob("*.py"):
        text = file.read_text(encoding="utf-8")
        assert "GroundTruth" not in text and "synth" not in text, file.name
