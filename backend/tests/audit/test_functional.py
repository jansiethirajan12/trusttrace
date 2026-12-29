"""AUDIT D: the ten scenarios of the brief, end to end: generator -> database -> engines -> API -> records.

Expected results come from the generator's answer key or from hand calculation, never from the engine itself.
"""

import pytest

from trusttrace.synth.generator import generate

SWEEPER, PAY_ADMIN = "agent:ledger-sweeper", {"resource": "app:payments-core", "action": "admin"}


@pytest.fixture(scope="module")
def truth():
    return generate(7)[1]


@pytest.fixture(scope="module")
def get(running):
    def ask(path, **params):
        answer = running.viewer.get(path, params=params)
        assert answer.status_code == 200, answer.text
        return answer.json()
    return ask


def subjects(get, rule):
    return {i["identity"] for i in get("/issues", rule=rule)}


def test_d01_an_unregistered_agent_is_discovered(get, truth):
    assert SWEEPER in subjects(get, "unregistered-identity") == truth.unregistered
    assert get(f"/identities/{SWEEPER}")["registered"] is False


def test_d02_a_missing_owner_is_detected(get, truth):
    assert subjects(get, "no-owner") == truth.expected("no-owner") == {"wl:batch-runner-03"}


def test_d03_an_excessive_delegated_permission_is_identified(get, truth):
    assert subjects(get, "excessive-delegation") == truth.expected("excessive-delegation")
    row = next(d for d in get("/delegations", identity=SWEEPER) if d["child"] == SWEEPER)
    assert row["verdict"] == "excessive" and "app:payments-core#admin" in row["unapproved"]


def test_d04_the_lineage_of_an_agent_is_reconstructed(get, truth):
    for (who, perm), chain in truth.lineage.items():
        line = get(f"/identities/{who}/lineage", resource=perm.resource, action=perm.action)
        assert (line["accountable_human"], *(s["identity"] for s in line["chain"])) == chain


def test_d05_an_unexpected_application_connection_is_identified(get, truth):
    assert subjects(get, "unexpected-connection") == truth.expected("unexpected-connection")
    job = get("/issues", rule="unexpected-connection", identity="wl:batch-runner-01")[0]
    assert "app:hr-suite" in job["affected"] and len(job["evidence"]) == 10


def test_d06_a_circular_delegation_is_detected(get):
    loop, = get("/issues", rule="circular-trust")
    assert {"agent:growth-lead", "agent:segment-finder"} == set(loop["affected"])


def test_d07_a_dormant_credential_is_identified(get, truth):
    found = get("/issues", rule="dormant-credential")
    assert {i["identity"] for i in found} == truth.expected("dormant-credential")
    old = next(i for i in found if i["identity"] == "agent:dev-companion")
    assert "cred:dev-companion-old" in old["evidence"] and old["confidence"] < 1


def test_d08_effective_permissions_are_calculated_correctly(get):
    """By hand: the parent holds five permissions, and reconcile-assistant receives all of them, and nothing else."""
    def held(who):
        return {(p["resource"], p["action"]) for p in get(f"/identities/{who}/authority")["permissions"]}
    parent = {("app:payments-core", "read"), ("app:payments-core", "admin"), ("app:settlement-engine", "read"),
              ("app:report-store", "write"), ("app:shipping-hub", "read")}
    assert held("agent:ops-orchestrator") == held("agent:reconcile-assistant") == parent
    assert held(SWEEPER) == {("app:payments-core", "read"), ("app:payments-core", "admin"), ("app:report-store", "write")}
    assert held("agent:dispatch-planner") == {("app:shipping-hub", "read")}


def test_d09_an_earlier_state_is_compared_with_the_present_one(get):
    c = get("/snapshots/compare", before="halden-freight-seed-7-2026-09-01", after="halden-freight-seed-7")
    assert SWEEPER in c["new_nodes"] and not c["gone_nodes"]
    gained = {i["identity"]: {p["permission"] for p in i["gained"]} for i in c["identities"]}
    assert "app:payments-core#deploy" in gained["ci:mobile-release"]
    assert "machine:gateway-2" in {n["id"] for n in c["changed_nodes"] if n["field"] == "owner"}


def test_d10_every_finding_can_be_traced_to_its_evidence(get):
    assert len({i["id"] for i in get("/issues")}) == len(get("/issues"))
    for issue in get("/issues"):
        assert issue["evidence"] and issue["why"] and 0 <= issue["confidence"] <= 1
        story = get(f"/issues/{issue['id']}")
        assert story["issue"] == issue and [a["id"] for a in story["affected"]] == issue["affected"]
        assert {m["record"] for m in story["timeline"]} == set(issue["evidence"])
        assert [m["at"] for m in story["timeline"]] == sorted(m["at"] for m in story["timeline"])
        for id in issue["evidence"][:4]:
            record = get(f"/evidence/{id}")
            assert record["id"] == id
            assert set(issue["affected"]) & {str(v) for v in record.values()}, (issue["rule"], id)


def test_every_planted_scenario_is_found_and_nothing_else_is_reported(get, truth):
    found = {(i["rule"], i["identity"]) for i in get("/issues")}
    assert found == {(s.rule, s.subject) for s in truth.scenarios}


def test_the_parts_that_describe_one_agent_stay_apart(get):
    """Lasting identity, running copy, credential, mandate and effective permission are five different answers."""
    who = "agent:query-runner"
    line = get(f"/identities/{who}/lineage", resource="app:analytics-lake", action="read")
    assert line["credentials"] == ["cred:insight-lead", "cred:query-runner"]
    assert len(line["instances"]) > 2 and all(i.startswith("run:query-runner-") for i in line["instances"])
    assert line["delegated_by"] == "agent:insight-lead" and line["how"] == "inherited"
    copies = get("/identities/agent:concierge/instances")
    assert [c["id"] for c in copies if not c["in_inventory"]] == ["run:concierge-x9"]
    pay = get(f"/identities/{SWEEPER}/lineage", **PAY_ADMIN)
    assert [c["id"] for c in pay["capabilities"]] == ["service:customer-payments"]


def test_search_filters_and_their_limits(get, running):
    assert {i["id"] for i in get("/identities", q="LEDGER")} == {SWEEPER}
    assert all(i["type"] == "sub_agent" for i in get("/identities", type="sub_agent"))
    assert len(get("/identities", limit=3)) == 3 and get("/identities", q="no such thing") == []
    for bad in ({"limit": 0}, {"limit": "many"}, {"q": "x" * 201}):
        assert running.viewer.get("/identities", params=bad).status_code == 422
    assert running.viewer.get("/issues", params={"rule": "nonsense"}).status_code == 422


def test_planned_connections_are_hypothetical_and_only_shown_on_request(get):
    today, with_plans = get("/graph"), get("/graph", planned=True)
    assert {e["classification"] for e in today["edges"]} == {"confirmed", "inferred"}
    plans = [e for e in with_plans["edges"] if e["status"] == "planned"]
    assert plans and {e["classification"] for e in plans} == {"hypothetical"}
    assert len(with_plans["edges"]) == len(today["edges"]) + len(plans)


def test_an_administrator_can_generate_a_company(api):
    made = api.admin.post("/snapshots", json={"seed": 3})
    assert made.status_code == 201 and made.json()["current"]
    assert api.viewer.get("/overview").json()["snapshot"] == made.json()["label"]
    assert api.admin.post("/snapshots", json={"seed": 3}).status_code == 409
    for bad in ({"seed": -1}, {"seed": 3, "as_of": "2030-01-01"}, {"seed": 3, "label": "../x"}, {"seed": 3, "extra": 1}, {}):
        assert api.admin.post("/snapshots", json=bad).status_code == 422
    assert api.analyst.post("/snapshots", json={"seed": 4}).status_code == 403
    assert api.admin.get("/audit").json()[-1]["action"] == "company.generated"
