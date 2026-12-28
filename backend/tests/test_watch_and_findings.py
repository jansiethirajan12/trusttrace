import json
import sys

import pytest

from trusttrace import watch
from trusttrace.engine.findings import investigate


def test_finding_includes_drift_and_debt_with_evidence(company):
    world, _, found = company
    f = investigate(found, "wl:batch-runner-03")["calculated"]
    assert f["drift"]["score"] > 30 and f["trust_debt"] > 0
    assert all(x["evidence"] for x in f["drift"]["timeline"])
    json.dumps(f)  # must be storable in the ledger


def test_report_runs(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["watch"])
    watch.main()
    out = capsys.readouterr().out
    assert "gradual" in out and "TRUST DEBT" in out and "wl:batch-runner-03" in out
    assert out.isascii()


def test_report_rejects_an_unknown_identity(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["watch", "--identity", "agent:nobody"])
    with pytest.raises(SystemExit):
        watch.main()
