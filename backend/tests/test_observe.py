import io
import json
import re

import pytest
from apitools import PASSWORD, SECRET
from fastapi.testclient import TestClient

from trusttrace.observe import configure_logging, log
from trusttrace.settings import Settings, SettingsError


@pytest.fixture
def lines():
    """Everything logged since the test began, one dict per line."""
    configure_logging("json")
    out = io.StringIO()
    log.handlers[-1].setStream(out)
    return lambda: [json.loads(x) for x in out.getvalue().splitlines()]


def test_each_request_gives_one_line_without_names_or_secrets(running, lines):
    running.viewer.get("/identities/agent:ledger-sweeper?password=hunter2")
    running.stranger.post("/auth/login", json={"username": "ana", "password": PASSWORD})
    one, two = [x for x in lines() if x["event"] == "request"]
    assert (one["route"], one["status"], one["user"]) == ("GET /identities/{id}", 200, "viewer") and one["ms"] > 0
    assert two["status"] == 401 and "user" not in two
    assert not re.search(f"sweeper|hunter2|{PASSWORD}|Bearer", json.dumps([one, two]))


def test_an_unexpected_error_gets_a_reference_and_shows_nothing_else(running, lines, monkeypatch):
    def broken():
        raise RuntimeError("database at 10.0.0.5 refused user bob")

    monkeypatch.setattr(running.app.state.analyses, "latest", broken)
    answer = running.viewer.get("/overview")
    reference = answer.headers["x-request-id"]
    assert answer.status_code == 500 and reference in answer.json()["detail"]
    assert "10.0.0.5" not in answer.text and "RuntimeError" not in answer.text
    error = next(x for x in lines() if x["event"] == "error")
    assert error["request"] == reference and "10.0.0.5" in error["trace"]
    known = running.admin.get("/status").json()["recent_errors"][0]
    assert (known["reference"], known["route"], known["kind"]) == (reference, "GET /overview", "RuntimeError")
    assert "10.0.0.5" not in str(known)


def test_status_counts_and_is_for_administrators(running):
    before = running.admin.get("/status").json()["requests"]
    running.viewer.get("/issues")
    after = running.admin.get("/status").json()
    assert after["requests"] == before + 2 and "GET /issues" in {r["route"] for r in after["routes"]}
    assert running.analyst.get("/status").status_code == 403


def test_unknown_addresses_share_one_counter(running):
    """Otherwise a visitor could fill the memory by inventing addresses."""
    for i in range(3):
        running.stranger.get(f"/invented-{i}")
    routes = [r["route"] for r in running.admin.get("/status").json()["routes"]]
    assert "unknown address" in routes and not any("invented" in r for r in routes)


def test_the_health_check_does_not_fill_the_log(running, lines):
    assert TestClient(running.app).get("/health").status_code == 200
    assert lines() == []


def test_text_lines_are_possible_and_other_styles_are_refused(running, capsys):
    configure_logging("text")
    running.viewer.get("/issues")
    assert "route=GET /issues" in capsys.readouterr().out
    with pytest.raises(SettingsError, match="LOG"):
        Settings("sqlite://", SECRET, log_format="xml")
