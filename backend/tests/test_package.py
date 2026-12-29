import copy
import json
from datetime import datetime
from io import BytesIO

import pytest
from pypdf import PdfReader

from trusttrace.ledger.package import check_package, cited
from trusttrace.ledger.pdf import to_pdf
from trusttrace.manage import main

AGENT = {"identity": "agent:ledger-sweeper"}


def words(pdf: bytes) -> str:
    return " ".join(" ".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages).split())


@pytest.fixture(scope="module")
def paths(running):
    finding = running.analyst.post("/findings", json=AGENT).json()["seq"]
    plan = running.analyst.post("/projects/prj-cloud-settlement/assessment").json()["seq"]
    return {"finding": f"/findings/{finding}/package", "plan": f"/findings/{plan}/package"}


@pytest.fixture(scope="module")
def package(running, paths):
    return running.viewer.get(paths["finding"]).json()


def test_the_package_holds_every_record_it_cites(running, package):
    ids = cited(package["entry"]["payload"]["finding"])
    assert len(ids) > 100 and [r["id"] for r in package["source_records"]] == ids and not package["records_not_found"]
    first = next(r for r in package["source_records"] if r["kind"] == "event")
    shown = running.viewer.get(f"/evidence/{first['id']}").json()
    assert {**first, "ts": datetime.fromisoformat(first["ts"])} == {**shown, "ts": datetime.fromisoformat(shown["ts"])}
    assert package["integrity"]["entry_unchanged"] and package["integrity"]["ledger_intact"]


def test_the_receiver_can_check_it_alone(package, tmp_path, capsys):
    file = tmp_path / "package.json"
    file.write_text(json.dumps(package), encoding="utf-8")
    main(["check-package", str(file)])
    assert package["entry"]["hash"] in capsys.readouterr().out


def test_changes_to_the_file_are_noticed(package, tmp_path):
    softer, thinner = copy.deepcopy(package), copy.deepcopy(package)
    softer["entry"]["payload"]["finding"]["rules"] = []
    thinner["source_records"].pop()
    assert "ALTERED" in check_package(softer)[1] and "INCOMPLETE" in check_package(thinner)[1]
    for nonsense in ({}, [], None, {"kind": "something else"}, {"kind": package["kind"]}):
        assert not check_package(nonsense)[0]
    file = tmp_path / "altered.json"
    file.write_text(json.dumps(softer), encoding="utf-8")
    with pytest.raises(SystemExit, match="ALTERED"):
        main(["check-package", str(file)])


def test_a_changed_source_record_is_noticed_too(package):
    """The finding holds a hash of every record it cites, so the records cannot be exchanged after the fact."""
    forged = copy.deepcopy(package)
    forged["source_records"][3]["kind"] = "something else"
    ok, message = check_package(forged)
    assert not ok and "ALTERED: 1 source records" in message and forged["source_records"][3]["id"] in message


def test_the_pdf_tells_the_whole_story(running, paths, package):
    answer = running.viewer.get(paths["finding"], params={"format": "pdf"})
    assert answer.headers["content-type"] == "application/pdf" and "attachment" in answer.headers["content-disposition"]
    text = words(answer.content)
    for part in ("Observed:", "Calculated", "Simulated:", "Assumptions", "Source records", "not that a vulnerability"):
        assert part in text
    solid = text.replace(" ", "")
    assert package["entry"]["hash"] in solid
    assert all(r["id"] in solid for r in package["source_records"])
    assert package["entry"]["payload"]["finding"]["simulated"]["recommendation"]["action"].replace(" ", "") in solid


def test_the_pdf_of_an_assessment_names_the_gates_and_the_judge(running, paths):
    text = words(running.viewer.get(paths["plan"], params={"format": "pdf"}).content)
    assert "not ready" in text and "Judged by built-in rules" in text and "Security gates" in text


def test_text_from_logs_cannot_change_the_document(package):
    """A name is chosen by whoever creates an account, perhaps an attacker."""
    hostile = copy.deepcopy(package)
    hostile["entry"]["payload"]["finding"]["observed"]["issues"][0]["detail"] = '<img src="file:///c:/secret.png"/><b>\u5b89\u5168'
    text = words(to_pdf(hostile))
    assert '<img src="file:///c:/secret.png"/><b>\\u5b89\\u5168' in text


def test_exports_are_audited_and_unknown_entries_refused(running, paths):
    running.viewer.get(paths["finding"], params={"format": "pdf"})
    newest = running.admin.get("/audit").json()[0]
    assert (newest["actor"], newest["action"], newest["detail"]["format"]) == ("viewer", "package.exported", "pdf")
    assert running.viewer.get("/findings/9999/package").status_code == 404
    assert running.viewer.get(paths["finding"], params={"format": "exe"}).status_code == 422


def test_a_missing_snapshot_is_admitted(api):
    from trusttrace.db.records import append_to_ledger
    with api.db.begin() as conn:
        append_to_ledger(conn, {"finding": {"id": "F-1", "evidence": ["ev-1"]}, "snapshot": "gone", "recorded_by": "x"})
    assert api.viewer.get("/findings/1/package").json()["records_not_found"] == ["ev-1"]
