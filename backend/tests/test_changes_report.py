import sys

import pytest

from trusttrace import changes


def run(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["changes", *args])
    changes.main()
    return capsys.readouterr().out


def test_overview_lists_every_project(monkeypatch, capsys):
    out = run(monkeypatch, capsys)
    assert out.count("prj-") == 7 and "advice" in out


def test_full_report_names_cause_and_remedy(monkeypatch, capsys):
    out = run(monkeypatch, capsys, "--project", "prj-cloud-settlement")
    for text in ("SIMULATION", "ci:build-08", "Daily settlement check", "NOT READY", "Still needs a person"):
        assert text in out
    out.encode("cp1252")  # must print in any Windows terminal


def test_unknown_project_lists_the_choices(monkeypatch, capsys):
    with pytest.raises(SystemExit):
        run(monkeypatch, capsys, "--project", "typo")
    assert "prj-refund-agent" in capsys.readouterr().err
