"""The enterprise register through the API: who may do what, and that answers fit together."""

import pytest

from trusttrace.governance.bank import ID, seed_bank

AT = f"/governance/{ID}"
HUB = f"{AT}/records/app:payments-hub"
RISK = {
    "kind": "risk",
    "id": "risk:test",
    "name": "Test",
    "reason": "a test",
    "values": {"category": "cloud", "cause": "a", "event": "b", "impact": "c"},
}


@pytest.fixture
def bank(api):
    with api.db.begin() as conn:
        seed_bank(conn)
    return api


def test_the_register_lists_records_owners_and_questions(bank):
    got = bank.viewer.get(f"{AT}/records").json()
    assert got["organisation"] == {
        "id": ID,
        "name": "Halden Bank",
        "about": "A fictional bank that replaces its payment platform",
        "today": "2026-12-01",
        "fixed_day": True,
    }
    assert sum(got["counts"].values()) == len(got["records"]) == 58
    assert sum(r["questions"] for r in got["records"]) == len(got["questions"])
    row = {r["id"]: r for r in got["records"]}
    assert row["app:customer-assist"]["owners"]["technical"] is None
    assert row["exception:shared-admin-account"]["status"] == "expired"  # calculated, not stored


def test_every_record_opens_and_says_the_same_as_the_list(bank):
    listed = bank.viewer.get(f"{AT}/records").json()
    for row in listed["records"]:
        one = bank.viewer.get(f"{AT}/records/{row['id']}").json()
        assert (one["status"], len(one["questions"]), one["kind"]) == (row["status"], row["questions"], row["kind"])
        assert one["history"][-1]["action"] == "created"
        assert {o["role"]: o["owner"] for o in one["owners"] if o["until"] is None} == {
            k: v for k, v in row["owners"].items() if v
        }


def test_a_route_reads_as_sentences_that_join_up(bank):
    got = bank.viewer.get(f"{AT}/records/agent:customer-assist/trace").json()
    payments = next(x for x in got["could_affect"] if x["id"] == "service:customer-payments")
    assert [(s["id"], s["sentence"]) for s in payments["route"]] == [
        ("app:payments-hub", "Customer Assist agent can use Payments Hub"),
        ("service:customer-payments", "Payments Hub supports Customer payments"),
    ]
    assert "not that anything has happened" in got["warning"]
    for direction in ("could_affect", "rests_on"):
        for x in got[direction]:
            assert x["route"][-1]["id"] == x["id"]


def test_a_record_is_added_connected_given_an_owner_and_changed(bank):
    made = bank.analyst.post(f"{AT}/records", json=RISK)
    assert made.status_code == 201 and made.json()["status"] == "identified"
    assert {q["rule"] for q in made.json()["questions"]} == {"no-owner", "risk-without-control", "risk-without-target"}
    linked = bank.analyst.post(
        f"{AT}/links", json={"source": "risk:test", "relation": "affects", "target": "app:core-ledger", "reason": "x"}
    )
    assert linked.status_code == 201 and linked.json()["links"][0]["sentence"] == "Test would affect Core Ledger"
    owned = bank.analyst.post(
        f"{AT}/records/risk:test/owner", json={"role": "risk", "owner": "human:elin-sandvik", "reason": "x"}
    )
    assert owned.json()["owners"][0]["approved_by"] is None  # nobody approved it here, so nothing else is claimed
    assert {q["rule"] for q in owned.json()["questions"]} == {"risk-without-control"}
    changed = bank.analyst.post(
        f"{AT}/records/risk:test/changes", json={"version": 1, "values": {"impact": "d"}, "reason": "clearer"}
    )
    assert (changed.json()["version"], changed.json()["values"]["impact"]) == (2, "d")
    assert [h["action"] for h in changed.json()["history"]] == ["changed", "owner changed", "connected", "created"]
    assert {h["by"] for h in changed.json()["history"]} == {"analyst"}
    end = bank.analyst.post(f"{AT}/links/{linked.json()['links'][0]['id']}/end", json={"reason": "wrong"})
    assert end.json()["links"] == [] and bank.viewer.get(f"{AT}/records/risk:test").json()["links"] == []
    log = [r["action"] for r in bank.admin.get("/audit").json()]
    assert log[:5] == [
        "governance.disconnected",
        "governance.changed",
        "governance.owner",
        "governance.connected",
        "governance.created",
    ]


@pytest.mark.parametrize(
    ("path", "body", "code"),
    [
        ("/records", {**RISK, "values": {}}, 422),
        ("/records", {**RISK, "id": "risk:release-error"}, 409),
        ("/records", {**RISK, "status": "closed"}, 422),
        ("/records", {**RISK, "reason": ""}, 422),
        ("/records/app:payments-hub/changes", {"version": 9, "values": {"purpose": "x"}, "reason": "x"}, 409),
        ("/records/app:nothing/changes", {"version": 1, "values": {"purpose": "x"}, "reason": "x"}, 404),
        (
            "/records/exception:agent-without-limits/changes",
            {"version": 1, "values": {"approved_by": "human:jonas-feld"}, "reason": "x"},
            422,
        ),
        ("/records/app:payments-hub/owner", {"role": "business", "owner": "agent:customer-assist", "reason": "x"}, 422),
        ("/links", {"source": "app:payments-hub", "relation": "mitigates", "target": "risk:release-error", "reason": "x"}, 422),
        ("/links", {"source": "app:payments-hub", "relation": "needs", "target": "app:core-ledger", "reason": "x"}, 409),
        ("/links/99999/end", {"reason": "x"}, 404),
        ("/links/99999999999999999999/end", {"reason": "x"}, 422),
    ],
    ids=str,
)
def test_a_refused_change_changes_nothing(bank, path, body, code):
    before = bank.viewer.get(f"{AT}/records").json(), bank.viewer.get(HUB).json()
    answer = bank.analyst.post(AT + path, json=body)
    assert answer.status_code == code and answer.json()["detail"]
    assert (bank.viewer.get(f"{AT}/records").json(), bank.viewer.get(HUB).json()) == before
    assert not [r for r in bank.admin.get("/audit").json() if r["action"].startswith("governance.")]


def test_viewers_read_but_do_not_change(bank):
    for path, body in (("/records", RISK), ("/links", {}), ("/records/app:payments-hub/owner", {}), ("/links/1/end", {})):
        assert bank.viewer.post(AT + path, json=body).status_code == 403


def test_unknown_names_are_answered_with_404(bank):
    for path in (
        "/governance/nobody/records",
        "/governance/nobody/records/app:payments-hub",
        f"{AT}/records/app:x",
        f"{AT}/records/app:x/trace",
    ):
        assert bank.viewer.get(path).status_code == 404


def test_the_form_description_fits_the_records(bank):
    model = bank.viewer.get("/governance/model").json()
    fields = {k["name"]: {f["name"] for f in k["fields"]} for k in model["kinds"]}
    for row in bank.viewer.get(f"{AT}/records").json()["records"][::7]:
        assert set(bank.viewer.get(f"{AT}/records/{row['id']}").json()["values"]) == fields[row["kind"]]
