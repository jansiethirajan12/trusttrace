"""The website's tests run on real API answers, stored in frontend/src/samples. This test fails when the API moves on.

To store fresh ones, run this in the backend folder:   python tests/test_workbench_samples.py
"""

import json
import sys
import time
from datetime import date
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[2] / "frontend" / "src" / "samples"
AGENT = {"identity": "agent:ledger-sweeper"}
OF_AGENT = "/identities/agent:ledger-sweeper"
LINEAGE = OF_AGENT + "/lineage?resource=app:payments-core&action=admin"
COMPARISON = "/snapshots/compare?before=halden-freight-seed-7-2026-09-01&after=halden-freight-seed-7"
BANK = "/governance/halden-bank"
FIXED = "fixed-for-the-sample"


def collect(viewer, analyst) -> dict[str, object]:
    recorded = analyst.post("/findings", json=AGENT).json()
    asked = {
        "overview": "/overview", "graph": "/graph", "identities": "/identities", "issues": "/issues",
        "changes": "/graph/changes?since=2026-08-01T00:00:00Z", "identity": OF_AGENT, "debt": "/debt",
        "authority": OF_AGENT + "/authority", "lineage": LINEAGE, "behaviour": OF_AGENT + "/behaviour",
        "drift": OF_AGENT + "/drift", "solved": "/identities/ci:web-release/drift",
        "credentials": "/identities/int:supplynet-feed/credentials", "evidence": "/evidence/dlg-01", "projects": "/projects",
        "assessment": "/projects/prj-cloud-settlement/assessment", "findings": "/findings",
        "snapshots": "/snapshots", "comparison": COMPARISON,
        "research": "/research", "finding": f"/findings/{recorded['seq']}", "verify": "/ledger/verify",
        "planned": "/graph?planned=true", "delegations": "/delegations?identity=agent:ledger-sweeper",
        "instances": "/identities/agent:concierge/instances", "records": "/snapshots/verify",
        "organisations": "/governance/organisations", "model": "/governance/model", "register": BANK + "/records",
        "application": BANK + "/records/app:core-ledger", "application-trace": BANK + "/records/svc:report-export/trace",
        "access": BANK + "/access", "access-identity": BANK + "/access/identities/agent:customer-assist",
        "access-plan": BANK + "/access/identities/human:priya-nair/plan?role=role:platform-operations",
        "access-leaving": BANK + "/access/identities/human:katya-moreno/plan?leaving=true",
        "risks": BANK + "/risks", "risk-agent": BANK + "/risks/risk:agent-excess-access",
        "risk-admins": BANK + "/risks/risk:privileged-misuse", "risk-data": BANK + "/risks/risk:customer-data-disclosure",
        "risk-cloud": BANK + "/risks/risk:cloud-concentration", "risk-dormant": BANK + "/risks/risk:dormant-accounts",
        "risk-release": BANK + "/risks/risk:release-error", "risk-messages": BANK + "/risks/risk:messaging-outage",
        "controls": BANK + "/controls", "control-eyes": BANK + "/controls/control:four-eyes-release",
        "control-review": BANK + "/controls/control:privileged-access-review",
        "control-sampling": BANK + "/controls/control:conversation-sampling",
        "control-proof": BANK + "/controls/control:statement-proofreading",
        "control-limits": BANK + "/controls/control:agent-tool-limits"}
    answers = {name: viewer.get(path).json() for name, path in asked.items()}
    first = next(i for i in answers["issues"] if i["identity"] == AGENT["identity"])
    answers["issue"] = viewer.get(f"/issues/{first['id']}").json()
    answers["rehearsal"] = analyst.post("/simulations/rehearse", json=AGENT).json()
    answers["containment"] = analyst.post("/simulations/containment", json=AGENT).json()
    answers["assistant"] = analyst.post("/assistant/answers", json={"task": "briefing", **AGENT}).json()
    answers["together"] = analyst.post("/simulations/projects-together", json={
        "projects": ["prj-parcel-tracking", "prj-message-cleanup", "prj-pay-messages"]}).json()
    analyst.post("/research/experiments", json={"companies": 1, "lost_events": 15, "lost_traces": 30, "lost_approvals": 5})
    while (made := viewer.get("/research/experiments").json())["running"]:
        time.sleep(1)
    answers["experiments"] = made
    answers["experiment"] = viewer.get(f"/research/experiments/{made['done'][0]['id']}").json()
    for e in (made["done"][0], answers["experiment"]):
        e.update(id=1, at="2026-12-01T09:00:00Z")
    answers["experiment"]["fingerprint"] = FIXED
    for i, snapshot in enumerate(answers["snapshots"]):
        snapshot["stored_at"] = f"2026-12-01T0{9 - i}:00:00Z"
    dated = ("application", "risk-", "control-")
    for entry in [h for k, v in answers.items() if k.startswith(dated) and "history" in v for h in v["history"]]:
        entry["at"] = "2026-12-01T09:00:00Z"
    # The ledger notes the real time, which also changes every hash. Everything else is the same on every run
    answers["findings"] = answers["findings"][:1]
    for entry in (answers["findings"][0], answers["finding"]):
        entry.update(seq=1, recorded_at="2026-12-01T09:00:00+00:00", hash=FIXED)
    answers["finding"]["previous"] = answers["verify"]["head"] = FIXED
    answers["verify"]["message"] = "1 entries verified"
    return answers


@pytest.mark.skipif(not FOLDER.exists(), reason="the website is not in this copy of the project")
def test_the_website_is_tested_with_current_answers(running):
    for name, answer in collect(running.viewer, running.analyst).items():
        stored = json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))
        assert stored == answer, f"{name}.json is out of date, see the top of this file"


def store() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tempfile import TemporaryDirectory

    from apitools import Api
    from dbtools import empty_database

    from trusttrace.db.engine import migrate
    from trusttrace.manage import add_bank, seed

    FOLDER.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as folder, empty_database("sqlite", Path(folder)) as engine:
        migrate(engine)
        seed(engine, 7)
        seed(engine, 7, day=date(2026, 9, 1))
        add_bank(engine)
        api = Api(engine.url.render_as_string(hide_password=False))
        for name, answer in collect(api.viewer, api.analyst).items():
            (FOLDER / f"{name}.json").write_text(json.dumps(answer, indent=1) + "\n", encoding="utf-8", newline="\n")
        api.db.dispose()


if __name__ == "__main__":
    store()
