"""Technology risk through the API: who sees what, who acts as whom, and who may change the method."""

from copy import deepcopy

import pytest
import sqlalchemy as sa

from trusttrace.governance import tables as t
from trusttrace.governance.access.store import add_member
from trusttrace.governance.bank import ID, seed_bank
from trusttrace.governance.risk.method import EXAMPLE

AT = f"/governance/{ID}/risks"
AGENT, CLOUD, MESSAGES = "risk:agent-excess-access", "risk:cloud-concentration", "risk:messaging-outage"
SOFIA, AMARA, JONAS = "human:sofia-lind", "human:amara-diallo", "human:jonas-feld"
SAMPLING = "control:conversation-sampling"
IMPACTS = dict.fromkeys(EXAMPLE["areas"], 4)
JUDGED = {"scenario": "s", "likelihood": 2, "likelihood_reason": "l", "impacts": IMPACTS, "impact_reason": "i",
          "controls": {SAMPLING: {"conclusion": "not-shown"}}}


@pytest.fixture
def bank(api):
    with api.db.begin() as conn:
        seed_bank(conn)
    return api


def test_the_list_says_the_same_as_each_risk(bank):
    got = bank.viewer.get(AT).json()
    assert got["may_choose"] is True and len(got["risks"]) == 7 and [m["version"] for m in got["methods"]] == [2, 1]
    for row in got["risks"]:
        one = bank.viewer.get(f"{AT}/{row['id']}").json()
        assert {k: one[k] for k in row} == row and len(one["open_questions"]) == row["questions"]
        assert (one["current"] or {}).get("residual") == row["residual"]
    assert sum(x["questions"] for x in got["risks"]) == len(got["questions"])


def test_an_unrated_risk_is_not_shown_as_a_small_one(bank):
    row = next(x for x in bank.viewer.get(AT).json()["risks"] if x["id"] == "risk:dormant-accounts")
    assert (row["inherent"], row["residual"], row["above"]) == (None, None, None) and row["questions"] == 1


def test_an_accepted_risk_keeps_its_rating_when_the_time_is_over(bank):
    one = bank.viewer.get(f"{AT}/{MESSAGES}").json()
    assert (one["status"], one["residual"], one["accepted_until"]) == ("acceptance-expired", "high", "2026-11-20")


def test_a_preview_calculates_and_stores_nothing(bank):
    before = bank.viewer.get(f"{AT}/{AGENT}").json()
    body = {"likelihood": 2, "impacts": IMPACTS, "controls": {SAMPLING: "not-shown"}}
    got = bank.viewer.post(f"{AT}/{AGENT}/preview", json=body).json()
    assert got["residual"] == "moderate" and "So it stays moderate." in got["why"]
    assert bank.viewer.get(f"{AT}/{AGENT}").json() == before
    refused = bank.viewer.post(f"{AT}/{AGENT}/preview", json={**body, "controls": {SAMPLING: "effective"}})
    assert refused.status_code == 422 and "no accepted evidence" in refused.json()["detail"]


def test_from_a_finding_to_a_new_risk_with_a_plan(bank):
    concern = next(c for c in bank.viewer.get(AT).json()["concerns"] if c["question"]["rule"] == "access-after-leaving")
    assert concern["risks"] == []
    made = bank.analyst.post(AT, json={
        "acting": JONAS, "id": "risk:old-rights", "name": "Rights after leaving", "category": "identity-and-access",
        "cause": "a", "event": "b", "impact": "c", "source": concern["question"]["what"], "reason": "Found in access",
        "affects": [concern["question"]["record"]], "owner": "human:henrik-solberg"})
    assert made.status_code == 201 and made.json()["residual"] is None
    after = next(c for c in bank.viewer.get(AT).json()["concerns"] if c["question"]["rule"] == "access-after-leaving")
    assert [x["id"] for x in after["risks"]] == ["risk:old-rights"]
    here = f"{AT}/risk:old-rights"
    rated = bank.analyst.post(f"{here}/assessments", json={**JUDGED, "acting": JONAS, "likelihood": 4, "controls": {}}).json()
    assert rated["waiting"]["residual"] == "high" and [x["id"] for x in rated["confirmers"]] == [AMARA, "human:henrik-solberg"]
    yes = {"agree": True, "reason": "Agrees"}
    done = bank.analyst.post(f"{AT}/assessments/{rated['waiting']['id']}/decision", json={**yes, "acting": AMARA}).json()
    assert done["residual"] == "high"
    plan = {"acting": JONAS, "kind": "reduce", "plan": "Remove them",
            "actions": [{"what": "End the access", "owner": JONAS, "due": "2026-12-10"}]}
    proposed = bank.analyst.post(f"{here}/treatments", json=plan).json()
    agreed = bank.analyst.post(f"{AT}/treatments/{proposed['proposal']['id']}/decision", json={**yes, "acting": AMARA}).json()
    action = agreed["treatment"]["actions"][0]["id"]
    worked = bank.analyst.post(f"{AT}/actions/{action}/done", json={"acting": JONAS, "reason": "Ended"}).json()
    assert worked["residual"] == "high" and worked["open_questions"][0]["rule"] == "reduction-not-shown"
    closed = bank.analyst.post(f"{here}/close", json={"acting": AMARA, "reason": "Done"})
    assert closed.status_code == 422 and "not been assessed again" in closed.json()["detail"]


def test_a_member_acts_as_themselves_and_cannot_accept_without_authority(bank):
    waiting = bank.viewer.get(f"{AT}/{CLOUD}").json()["waiting"]["id"]
    with bank.db.begin() as conn:
        conn.execute(sa.update(t.organisations).values(frozen_on=None))
        add_member(conn, ID, "analyst", SOFIA)
    body = {"agree": True, "reason": "x"}
    for acting in (None, AMARA):  # claiming to be somebody else does not help
        got = bank.analyst.post(f"{AT}/assessments/{waiting}/decision", json={**body, "acting": acting})
        assert got.status_code == 422, got.text


def test_only_administrators_change_the_method(bank):
    body = {"based_on": 2, "body": {**deepcopy(EXAMPLE), "most": 2}, "reason": "Less credit for controls"}
    url = f"{AT}/method/versions"
    assert bank.viewer.post(url, json=body).status_code == 403 and bank.analyst.post(url, json=body).status_code == 403
    got = bank.admin.post(url, json=body)
    assert got.status_code == 201 and [m["version"] for m in got.json()["methods"]] == [3, 2, 1]
    assert all(x["outdated"] for x in got.json()["risks"] if x["residual"])
    assert got.json()["methods"][0]["made_by"] == "admin"
    assert bank.admin.post(url, json=body).status_code == 409
    wrong = bank.admin.post(url, json={**body, "based_on": 3, "body": {"likelihood": "high"}})
    assert wrong.status_code == 422 and "does not say" in wrong.json()["detail"]


@pytest.mark.parametrize("path", ["", f"/{AGENT}"])
def test_outsiders_see_nothing_and_viewers_change_nothing(bank, path):
    assert bank.viewer.post(f"{AT}/{AGENT}/assessments", json=JUDGED).status_code == 403
    assert bank.viewer.post(AT, json={}).status_code == 403
    with bank.db.begin() as conn:
        conn.execute(sa.update(t.organisations).values(frozen_on=None))
    assert bank.viewer.get(AT + path).status_code == 404


def test_what_is_not_there_or_misspelled(bank):
    assert bank.viewer.get(f"{AT}/app:payments-hub").status_code == 404
    assert bank.viewer.post(f"{AT}/risk:none/preview", json={"likelihood": 1, "impacts": {}, "controls": {}}).status_code == 404
    yes = {"acting": AMARA, "agree": True, "reason": "x"}
    assert bank.analyst.post(f"{AT}/assessments/999/decision", json=yes).status_code == 404
    assert bank.analyst.post(f"{AT}/{AGENT}/assessments", json={**JUDGED, "rating": "low", "acting": JONAS}).status_code == 422


def test_a_passed_on_right_is_taken_back_through_the_api(bank):
    at = f"/governance/{ID}/access"
    agent = bank.viewer.get(f"{at}/identities/agent:customer-assist").json()
    row = next(p for p in agent["passed"] if "elease" in p["permission"])
    got = bank.analyst.post(f"{at}/passed/{row['id']}/end", json={"acting": SOFIA, "reason": "Not needed"}).json()
    assert got["conflicts"] == [] and not next(p for p in got["passed"] if p["id"] == row["id"])["works"]
    concerns = bank.viewer.get(AT).json()["concerns"]
    assert not any(c["question"]["record"] == "agent:customer-assist" for c in concerns)
