import json

import pytest

from trusttrace.engine.discovery import discover
from trusttrace.engine.findings import investigate
from trusttrace.synth.generator import generate

AGENT = {"identity": "agent:ledger-sweeper"}
REVOKE = {"kind": "revoke-permission", "identity": "agent:reconcile-assistant", "resource": "app:payments-core",
          "action": "admin"}


def test_viewer_can_look_but_not_simulate_or_record(running):
    for path in ("/simulations/rehearse", "/simulations/containment", "/findings"):
        assert running.viewer.post(path, json=AGENT).status_code == 403
    assert running.viewer.get("/findings").status_code == 200


def test_rehearsal_is_marked_as_a_simulation(running):
    r = running.analyst.post("/simulations/rehearse", json=AGENT).json()
    assert r["warning"].startswith("Simulation") and r["assumptions"]
    assert r["exposure"] == 20 and r["path_count"] == len(r["paths"]) == 4
    assert {x for p in r["paths"] for x in p["rules"]} == set(r["rules"])


def test_recommended_fix_gives_the_same_result_when_tried_by_hand(running):
    best = running.analyst.post("/simulations/containment", json=AGENT).json()["recommendation"]
    mine = running.analyst.post("/simulations/fixes", json={**AGENT, "fixes": [REVOKE]}).json()
    assert best["action"] == mine["action"] and best["breaks_nothing_known"]
    assert {k: mine[k] for k in best} == best


def test_a_stolen_credential_is_a_different_attack_with_a_different_answer(running):
    stolen = {**AGENT, "credential": "cred:ledger-sweeper"}
    whole, secret = (running.analyst.post("/simulations/rehearse", json=j).json() for j in (AGENT, stolen))
    assert whole["targets"] == secret["targets"] and secret["credential"] == "cred:ledger-sweeper"
    rotate = {"kind": "rotate-credential", **AGENT, "ref": "cred:ledger-sweeper"}
    tried = [running.analyst.post("/simulations/fixes", json={**j, "fixes": [rotate]}).json() for j in (AGENT, stolen)]
    assert [t["exposure_after"] for t in tried] == [20, 0]
    assert running.analyst.post("/simulations/containment", json=stolen).json()["recommendation"]["exposure_after"] == 0


def test_attack_rules_can_be_left_out_and_the_log_says_so(running):
    sent = {**AGENT, "without_rules": ["service-disruption", "implied-access"]}
    r = running.analyst.post("/simulations/rehearse", json=sent).json()
    assert r["without_rules"] == ["implied-access", "service-disruption"] and r["exposure"] < 20
    latest = running.admin.get("/audit").json()[0]
    assert latest["action"] == "simulation.rehearse" and "service-disruption" in json.dumps(latest)


@pytest.mark.parametrize("extra", [{"credential": "cred:web-release"}, {"credential": "nope"}, {"without_rules": ["magic"]},
                                   {"without_rules": ["use-permission"]}, {"unknown": 1}])
@pytest.mark.parametrize("path", ["rehearse", "containment"])
def test_impossible_assumptions_are_refused(running, path, extra):
    assert running.analyst.post(f"/simulations/{path}", json={**AGENT, **extra}).status_code == 422


def test_the_rehearsal_names_where_to_stop_it_and_what_else_would_suffer(running):
    r = running.analyst.post("/simulations/rehearse", json=AGENT).json()
    best = r["containment_points"][0]
    # The fourth target, daily-settlement, is reached through the report store. That is part of the agent's real job
    assert best == {"state": "app:payments-core|admin", "removes": 15, "share": 0.75,
                    "protects": sorted(set(r["targets"]) - {"service:daily-settlement"})}
    assert {d["id"] for d in r["downstream"]} >= {t for t in r["targets"] if t.startswith("service:")}


def test_simulating_changes_nothing(running):
    before = running.viewer.get("/graph").json()
    running.analyst.post("/simulations/fixes", json={**AGENT, "fixes": [
        REVOKE, {"kind": "disable-identity", "identity": "agent:reconcile-assistant"}]})
    assert running.viewer.get("/graph").json() == before


@pytest.mark.parametrize("fix", [
    {**REVOKE, "identity": "agent:nobody"}, {**REVOKE, "resource": "app:typo"}, {**REVOKE, "action": None},
    {"kind": "remove-delegation", "ref": "nope"}, {"kind": "rotate-credential", **AGENT, "ref": "nope"},
    {"kind": "restrict-tool", **AGENT, "ref": "app:typo"}, {"kind": "delete-everything", **AGENT}])
def test_a_fix_that_matches_nothing_is_an_error_not_a_safe_result(running, fix):
    assert running.analyst.post("/simulations/fixes", json={**AGENT, "fixes": [fix]}).status_code == 422


def test_recorded_finding_is_the_engines_own_and_the_chain_verifies(running):
    made = running.analyst.post("/findings", json=AGENT)
    assert made.status_code == 201
    expected = investigate(discover(generate(7)[0]), AGENT["identity"])
    assert made.json()["finding"] == json.loads(json.dumps(expected))
    running.analyst.post("/findings", json={"identity": "wl:batch-runner-03"})
    stored = running.viewer.get(f"/findings/{made.json()['seq']}").json()
    assert stored["payload"]["recorded_by"] == "analyst" and stored["hash"] == made.json()["hash"]
    check = running.viewer.get("/ledger/verify").json()
    assert check["intact"]
    assert not running.viewer.get("/ledger/verify", params={"expected_head": "0" * 64}).json()["intact"]


def test_caller_cannot_supply_their_own_finding(running):
    assert running.analyst.post("/findings", json={**AGENT, "finding": {"rules": []}}).status_code == 422


def test_simulations_and_findings_are_audited(running):
    running.analyst.post("/simulations/rehearse", json=AGENT)
    running.analyst.post("/findings", json=AGENT)
    actions = {r["action"] for r in running.admin.get("/audit").json() if r["actor"] == "analyst"}
    assert {"simulation.rehearse", "finding.recorded"} <= actions
