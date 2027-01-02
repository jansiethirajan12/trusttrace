"""Control assurance through the API: what each role may do, and that page and list say the same."""

import base64

import pytest

from trusttrace.governance.bank import seed_bank
from trusttrace.governance.controls.files import LARGEST

AT = "/governance/halden-bank/controls"
SOFIA, AMARA, JONAS, TOBIAS = "human:sofia-lind", "human:amara-diallo", "human:jonas-feld", "human:tobias-renner"
EYES, REVIEW, SAMPLING = "control:four-eyes-release", "control:privileged-access-review", "control:conversation-sampling"
PROOF, LIMITS = "control:statement-proofreading", "control:agent-tool-limits"
ACCESS_Q3, SAMPLE_47 = "evidence:access-review-q3", "evidence:conversation-sample-w47"
OPERATION = {
    "aspect": "operation",
    "way": "inspection",
    "procedure": "x",
    "finding": "x",
    "period_start": "2026-07-01",
    "period_end": "2026-09-30",
    "population": 22,
    "passed": 22,
    "failed": 0,
    "unknown": 0,
    "evidence": [ACCESS_Q3],
}


@pytest.fixture
def bank(api):
    with api.db.begin() as conn:
        seed_bank(conn)
    return api


def test_the_list_says_the_same_as_each_control(bank):
    got = bank.viewer.get(AT).json()
    assert (
        len(got["controls"]) == 7
        and got["may_choose"] is True
        and set(got["standard"]["questions"]) == {"cause", "person", "often", "reaction", "trace"}
    )
    for row in got["controls"]:
        one = bank.viewer.get(f"{AT}/{row['id']}").json()
        assert {k: one[k] for k in row} == row and len(one["open_questions"]) == row["questions"]
        assert row["counts"] == (row["design"]["good"] and row["operation"]["code"] in ("effective", "partly"))
    assert {c["id"] for c in got["controls"] if c["counts"]} == {EYES, "control:release-approval"}


def test_a_preview_calculates_and_stores_nothing(bank):
    before = bank.viewer.get(f"{AT}/{REVIEW}").json()
    said = bank.viewer.post(f"{AT}/{REVIEW}/tests/preview", json={**OPERATION, "passed": 19, "failed": 3}).json()
    assert said["code"] == "failed" and "3 of 22 went wrong" in " ".join(said["why"])
    assert bank.viewer.get(f"{AT}/{REVIEW}").json() == before


def test_a_file_is_reviewed_by_somebody_else_and_comes_back_only_as_a_download(bank):
    sheet = b"%PDF-1.7 <script>alert(1)</script>"
    body = {"content": "All 22 accounts", "file_name": "review.pdf", "file": base64.b64encode(sheet).decode()}
    done = bank.analyst.post(f"{AT}/evidence/{ACCESS_Q3}/submissions", json={**body, "acting": JONAS})
    assert done.status_code == 201
    e = next(e for e in done.json()["evidence"] if e["id"] == ACCESS_Q3)
    assert e["status"] == "submitted" and [p["id"] for p in e["may_review"]] == [AMARA] and not e["may_submit"]
    got = bank.viewer.get(f"{AT}/submissions/{e['submissions'][0]['id']}/file")
    assert got.content == sheet and got.headers["content-type"] == "application/octet-stream"
    assert got.headers["content-disposition"].startswith("attachment") and got.headers["x-content-type-options"] == "nosniff"
    review = {"outcome": "accepted", "valid_until": "2027-03-31", "reason": "Complete"}
    assert bank.analyst.post(f"{AT}/evidence/{ACCESS_Q3}/decision", json={**review, "acting": JONAS}).status_code == 422
    assert bank.analyst.post(f"{AT}/evidence/{ACCESS_Q3}/decision", json={**review, "acting": AMARA}).status_code == 200
    made = bank.analyst.post(f"{AT}/{REVIEW}/tests", json={**OPERATION, "acting": TOBIAS}).json()
    assert (
        made["operation"]["code"] == "incomplete" and made["tests"][0]["says"]["code"] == "effective"
    )  # waits to be confirmed
    sure = bank.analyst.post(
        f"{AT}/tests/{made['tests'][0]['id']}/decision", json={"agree": True, "reason": "x", "acting": AMARA}
    )
    assert sure.json()["counts"] is True


@pytest.mark.parametrize(("body", "code"), [
    ({"file_name": "x.pdf"}, 422), ({"file": "eA=="}, 422), ({"file_name": "x.pdf", "file": "%%%"}, 422), ({}, 422),
    ({"file_name": "x.exe", "file": "TVo="}, 422), ({"file_name": "x.pdf", "file": "TVo="}, 422), ({"reference": "x\x00"}, 422),
    ({"file_name": "x.txt", "file": "A" * (LARGEST * 4 // 3 + 8)}, 422), ({"file_name": "x.txt", "file": "A" * 1_100_000}, 413),
    ({"reference": "x", "status": "accepted"}, 422),
])  # fmt: skip
def test_bad_uploads_are_refused_and_change_nothing(bank, body, code):
    got = bank.analyst.post(f"{AT}/evidence/{ACCESS_Q3}/submissions", json={"acting": JONAS, "content": "x", **body})
    assert got.status_code == code
    now = bank.viewer.get(f"{AT}/{REVIEW}").json()["evidence"][0]
    assert now["status"] == "incomplete" and len(now["submissions"]) == 1


def test_a_failure_becomes_an_issue_that_cannot_be_closed_by_saying_so(bank):
    failed = bank.viewer.get(f"{AT}/{PROOF}").json()["tests"][0]
    assert failed["deficient"] and failed["issue"] is None
    body = {"name": "Late", "description": "x", "severity": "medium", "owner": SOFIA, "due": "2026-12-20", "reason": "x"}
    page = bank.analyst.post(f"{AT}/tests/{failed['id']}/issue", json={**body, "acting": AMARA}).json()
    issue = page["issues"][0]
    assert page["tests"][0]["issue"] == issue["id"] and issue["obstacles"] == ["nobody has said that it was put right"]
    page = bank.analyst.post(f"{AT}/issues/{issue['id']}/repair", json={"acting": SOFIA, "reason": "Fixed"}).json()
    assert page["issues"][0]["status"] == "awaiting-validation"
    refused = bank.analyst.post(f"{AT}/issues/{issue['id']}/close", json={"acting": AMARA, "reason": "x"})
    assert refused.status_code == 422 and "has not been tested since" in refused.json()["detail"]


def test_a_new_control_lowers_nothing_until_it_was_tested(bank):
    body = {
        "id": "control:cloud-watch",
        "name": "Watch",
        "objective": "x",
        "nature": "detective",
        "frequency": "daily",
        "evidence_needed": "a list",
        "risks": ["risk:cloud-concentration"],
        "owner": SOFIA,
        "reason": "x",
        "acting": JONAS,
    }
    made = bank.analyst.post(AT, json=body).json()
    assert (made["status"], made["counts"], made["design"]["code"], made["operation"]["code"]) == (
        "proposed",
        False,
        "not-assessed",
        "not-in-use",
    )
    answers = {k: {"answer": "yes", "reason": "x"} for k in bank.viewer.get(AT).json()["standard"]["questions"]}
    here = f"{AT}/control:cloud-watch"
    test = {"aspect": "design", "way": "inspection", "procedure": "x", "finding": "x", "answers": answers, "acting": TOBIAS}
    id = bank.analyst.post(f"{here}/tests", json=test).json()["tests"][0]["id"]
    bank.analyst.post(f"{AT}/tests/{id}/decision", json={"agree": True, "reason": "x", "acting": JONAS})
    page = bank.analyst.post(f"{here}/start", json={"reason": "x", "acting": JONAS}).json()
    assert page["status"] == "in-operation" and page["operation"]["code"] == "missing" and not page["counts"]
    asked = {
        "id": "evidence:watch",
        "name": "List",
        "description": "x",
        "period_start": "2026-11-01",
        "period_end": "2026-11-30",
        "due": "2026-12-10",
        "owner": SOFIA,
        "reason": "x",
        "acting": JONAS,
    }
    page = bank.analyst.post(f"{here}/evidence", json=asked).json()
    assert page["evidence"][0]["status"] == "requested" and page["evidence"][0]["may_submit"][0]["id"] == SOFIA
    assert bank.analyst.post(f"{here}/retire", json={"reason": "x", "acting": JONAS}).json()["status"] == "retired"


def test_taking_a_review_is_visible(bank):
    page = bank.analyst.post(f"{AT}/evidence/{SAMPLE_47}/take", json={"reason": "x", "acting": AMARA}).json()
    assert page["id"] == SAMPLING and page["evidence"][0]["status"] == "under-review"


STEPS = ["", f"/{EYES}/tests", "/tests/1/decision", "/tests/1/issue", "/issues/x/repair", "/issues/x/close",
         f"/{EYES}/evidence",
         f"/evidence/{ACCESS_Q3}/submissions", f"/evidence/{ACCESS_Q3}/take", f"/evidence/{ACCESS_Q3}/decision",
         f"/{EYES}/start", f"/{EYES}/retire"]  # fmt: skip


@pytest.mark.parametrize("path", STEPS)
def test_viewers_change_nothing_and_strangers_see_nothing(bank, path):
    assert bank.viewer.post(AT + path, json={}).status_code == 403
    assert bank.analyst.post(AT.replace("halden-bank", "none") + path, json={}).status_code == 404


def test_what_is_not_there(bank):
    for path in ("/control:none", "/risk:privileged-misuse", "/submissions/1/file", "/submissions/999/file"):
        assert bank.viewer.get(AT + path).status_code == 404
    last = {"reason": "x", "acting": JONAS}
    for path in (
        "/control:none/start",
        "/issues/issue:none/repair",
        "/issues/risk:privileged-misuse/close",
        "/evidence/app:core-ledger/take",
    ):
        assert bank.analyst.post(AT + path, json=last).status_code == 404
    assert bank.analyst.post(f"{AT}/tests/999/decision", json={**last, "agree": True}).status_code == 404
