import json

import pytest

from trusttrace.engine.assessment import report
from trusttrace.engine.change import ChangeLab
from trusttrace.engine.discovery import discover
from trusttrace.synth.generator import generate

PLAN = {
    "name": "Invoice bot", "kind": "ai-agent",
    "items": [{"id": "agent:invoice-bot", "type": "ai_agent", "owner": "human:mara-lindqvist", "purpose": "reads invoices"}],
    "permissions": [{"identity": "agent:invoice-bot", "resource": "app:procurement", "action": "read"}],
    "approvals": [{"identity": "agent:invoice-bot", "approver": "human:security-board",
                   "scope": [{"resource": "app:procurement", "action": "read"}]}],
}


def test_projects_are_listed_with_the_verdicts_of_the_answer_key(running):
    truth = generate(7)[1]
    rows = running.viewer.get("/projects").json()
    assert {r["id"]: r["verdict"] for r in rows} == truth.project_verdict


def test_assessment_is_exactly_what_the_engine_says(running):
    world = discover(generate(7)[0]).world
    for p in world.projects:
        got = running.viewer.get(f"/projects/{p.id}/assessment").json()
        assert got.pop("warning").startswith("Simulation")
        assert got == json.loads(json.dumps(report(ChangeLab(world), p)))


def test_own_plan_is_assessed_but_not_stored(running):
    before = running.viewer.get("/projects").json(), running.viewer.get("/graph").json()
    assert running.analyst.post("/simulations/change", json=PLAN).json()["verdict"] == "ready"
    assert (running.viewer.get("/projects").json(), running.viewer.get("/graph").json()) == before


def test_same_plan_without_its_approval_fails(running):
    got = running.analyst.post("/simulations/change", json={**PLAN, "approvals": []}).json()
    assert got["verdict"] == "not ready" and got["rules"] == ["approval"]


@pytest.mark.parametrize("change", [
    {"permissions": [{"identity": "agent:typo", "resource": "app:procurement", "action": "read"}]},
    {"items": [{"id": "app:wiki", "type": "application"}]}, {"removes": ["grant-typo"]}, {"permision": []},
    {"items": [{"id": f"svc:x{i}", "type": "service_account"} for i in range(51)]}])
def test_a_faulty_plan_is_an_error_not_a_pass(running, change):
    assert running.analyst.post("/simulations/change", json={**PLAN, **change}).status_code == 422


def test_viewers_may_read_assessments_but_not_make_or_record_them(running):
    url = "/projects/prj-refund-agent/assessment"
    assert running.viewer.get(url).status_code == 200
    assert running.viewer.post(url).status_code == 403
    assert running.viewer.post("/simulations/change", json=PLAN).status_code == 403
    assert running.viewer.get("/projects/prj-nothing/assessment").status_code == 404


def test_recorded_assessment_joins_the_same_ledger(running):
    running.analyst.post("/findings", json={"identity": "agent:ledger-sweeper"})
    made = running.analyst.post("/projects/prj-cloud-settlement/assessment")
    assert made.status_code == 201
    subjects = [f["subject"] for f in running.viewer.get("/findings").json()]
    assert {"prj-cloud-settlement", "agent:ledger-sweeper"} <= set(subjects)
    assert running.viewer.get("/ledger/verify").json()["intact"]
