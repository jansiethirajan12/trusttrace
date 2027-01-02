"""Access governance through the API: who sees what, who acts as whom, and logging out."""

import re

import pytest
import sqlalchemy as sa

from trusttrace.governance import tables as t
from trusttrace.governance.access.store import add_member
from trusttrace.governance.bank import ID, seed_bank

AT = f"/governance/{ID}/access"
PRIYA, KATYA, JONAS = "human:priya-nair", "human:katya-moreno", "human:jonas-feld"
PLATFORM = "role:platform-operations"


@pytest.fixture
def bank(api):
    with api.db.begin() as conn:
        seed_bank(conn)
    return api


def real(db):
    """Turns the bank into an organisation that lives on today's date, as a real one would."""
    with db.begin() as conn:
        conn.execute(sa.update(t.organisations).values(frozen_on=None))


def test_the_overview_shows_what_does_not_fit(bank):
    got = bank.viewer.get(AT).json()
    assert got["may_choose"] is True and got["acting_as"] is None
    rows = {x["id"]: x for x in got["identities"]}
    assert rows[PRIYA]["manager"] == "Katya Moreno" and rows[PRIYA]["questions"] == 2
    assert len(got["questions"]) == sum(x["questions"] for x in rows.values()) == 10
    waiting = {q["id"]: q for q in got["requests"]}
    assert [s["step"] for s in waiting[2]["missing"]] == ["owner", "security"] and waiting[2]["last_day"] == "2026-12-14"
    assert got["policy"]["privileged_review_days"] == 90


def test_every_identity_opens_and_says_the_same_as_the_list(bank):
    for row in bank.viewer.get(AT).json()["identities"]:
        one = bank.viewer.get(f"{AT}/identities/{row['id']}").json()
        assert len(one["questions"]) == row["questions"] and sum(a["active"] for a in one["access"]) == row["access"]
        assert sum(c["privileged"] for c in one["can"]) == row["privileged"]


def test_the_agent_shows_through_whom_it_can_act(bank):
    got = bank.viewer.get(f"{AT}/identities/agent:customer-assist").json()
    through = {c["permission"]: c["through"] for c in got["can"]}
    assert through["Release a payment"] == ["Katya Moreno", "Customer Assist agent"]
    assert got["conflicts"][0]["first"] == ["Create a payment"] and {p["works"] for p in got["passed"]} == {True}


def test_a_move_from_plan_to_new_access(bank):
    plan = bank.viewer.get(f"{AT}/identities/{PRIYA}/plan?role={PLATFORM}").json()
    assert plan["kind"] == "mover" and KATYA in [p["id"] for p in plan["allowed"]]
    body = {"acting": KATYA, "reason": "New job", "role": PLATFORM, "seal": plan["seal"]}
    got = bank.analyst.post(f"{AT}/identities/{PRIYA}/changes", json=body).json()
    assert got["can"] == [] and got["requests"][0]["status"] == "open"
    again = bank.analyst.post(f"{AT}/identities/{PRIYA}/changes", json=body)
    assert again.status_code == 409
    id = got["requests"][0]["id"]
    done = bank.analyst.post(f"{AT}/requests/{id}/decisions", json={
        "acting": "human:henrik-solberg", "approve": True, "reason": "Fits"})
    assert done.json()["status"] == "approved"
    assert len(bank.viewer.get(f"{AT}/identities/{PRIYA}").json()["can"]) == 2
    with bank.db.connect() as conn:
        history = conn.execute(sa.select(t.history.c.by, t.history.c.after).where(t.history.c.action == "access given")).first()
    assert history.by == "analyst" and history.after["person"] == "human:henrik-solberg"  # both names are kept


def test_joining_asking_reviewing_and_ending(bank):
    made = bank.analyst.post(f"{AT}/joiners", json={
        "acting": KATYA, "reason": "Starts today", "id": "human:new-one", "name": "New One", "purpose": "Enters payments",
        "manager": KATYA, "role": "role:payment-operations"})
    assert made.status_code == 201 and made.json()["can"] == [] and made.json()["department"] == "Payments"
    asked = bank.analyst.post(f"{AT}/requests", json={
        "acting": PRIYA, "reason": "Look things up", "identity": PRIYA, "permission": "app:access-vault#view-accounts",
        "basis": "temporary", "last_day": "2026-12-31"})
    assert asked.status_code == 201
    q = asked.json()["requests"][0]
    assert q["last_day"] == "2026-12-31"
    gone = bank.analyst.post(f"{AT}/requests/{q['id']}/withdrawal", json={"acting": PRIYA, "reason": "Not needed"})
    assert gone.json()["status"] == "withdrawn"
    review = bank.analyst.post(f"{AT}/reviews", json={"acting": JONAS, "name": "R", "scope": "privileged", "due": "2026-12-20"})
    assert review.status_code == 201
    assert bank.analyst.post(f"{AT}/reviews/{review.json()['id']}/close", json={"acting": JONAS}).status_code == 422
    for i in review.json()["items"]:
        body = {"acting": i["able"][0]["id"], "keep": True, "reason": "Needed"}
        assert bank.analyst.post(f"{AT}/reviews/entries/{i['id']}/decision", json=body).status_code == 200
    assert bank.analyst.post(f"{AT}/reviews/{review.json()['id']}/close", json={"acting": JONAS}).json()["closed_on"]
    right = bank.viewer.get(f"{AT}/identities/{PRIYA}").json()["access"][0]["id"]
    ended = bank.analyst.post(f"{AT}/rights/{right}/end", json={"acting": KATYA, "reason": "Too much"}).json()
    assert [a["active"] for a in ended["access"] if a["id"] == right] == [False]


def test_readers_change_nothing(bank):
    for path, body in (("/requests", {"reason": "x", "identity": PRIYA}),
                       ("/requests/2/decisions", {"reason": "x", "approve": True}),
                       ("/reviews", {"name": "x", "scope": "all", "due": "2026-12-20"}), ("/rights/1/end", {"reason": "x"})):
        assert bank.viewer.post(AT + path, json=body).status_code == 403


# --- who a login is --------------------------------------------------------


def test_in_a_real_organisation_a_login_is_one_person(bank):
    real(bank.db)
    with bank.db.begin() as conn:
        add_member(conn, ID, "analyst", KATYA)
    assert bank.analyst.get(AT).json()["acting_as"] == KATYA
    body = {"approve": True, "reason": "x"}
    assert bank.analyst.post(f"{AT}/requests/2/decisions", json={**body, "acting": JONAS}).status_code == 422
    got = bank.analyst.post(f"{AT}/requests/1/decisions", json=body)
    assert got.status_code == 201 and got.json()["decisions"][0]["person"] == "Katya Moreno"


def test_a_member_without_a_person_can_only_look(bank):
    real(bank.db)
    with bank.db.begin() as conn:
        add_member(conn, ID, "analyst")
    assert bank.analyst.get(AT).json()["may_choose"] is False
    got = bank.analyst.post(f"{AT}/requests/1/decisions", json={"approve": True, "reason": "x", "acting": KATYA})
    assert got.status_code == 422 and "not connected" in got.json()["detail"]


def test_a_foreign_organisation_looks_like_one_that_does_not_exist(bank):
    """Tried on every request about an organisation, also those that will be added later."""
    real(bank.db)
    tried = 0
    for path, methods in bank.app.openapi()["paths"].items():
        if not path.startswith("/governance/{org}"):
            continue
        for method in methods:
            answers = []
            for org in (ID, "no-such-bank"):
                at = re.sub(r"\{.*?\}", "1", path.replace("{org}", org))
                got = bank.admin.request(method, at, json={})
                answers.append((got.status_code, got.text.replace(org, "ORG")))
            assert answers[0] == answers[1] and answers[0][0] == 404, (method, path, answers)
            tried += 1
    assert tried >= 18
    assert bank.admin.get("/governance/organisations").json() == []


def test_membership_opens_one_organisation_for_one_login(bank):
    real(bank.db)
    with bank.db.begin() as conn:
        add_member(conn, ID, "viewer")
    assert bank.viewer.get(AT).status_code == 200 and bank.analyst.get(AT).status_code == 404
    assert [o["id"] for o in bank.viewer.get("/governance/organisations").json()] == [ID]


# --- logging out ------------------------------------------------------------


def test_a_token_is_worth_nothing_after_logging_out(bank):
    assert bank.viewer.get(AT).status_code == 200
    assert bank.viewer.post("/auth/logout").status_code == 204
    assert bank.viewer.get(AT).status_code == 401 and bank.viewer.post("/auth/logout").status_code == 401
    assert bank.analyst.get(AT).status_code == 200  # nobody else is affected
