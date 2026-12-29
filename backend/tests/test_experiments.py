"""The Research Lab's own experiments. Only two tests really measure; the others use a stand-in, because measuring is slow."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
import sqlalchemy as sa

from trusttrace.api import experiments as endpoint
from trusttrace.research.experiment_run import run
from trusttrace.research.experiments import APPROACHES, COMPARED, Settings, render
from trusttrace.research.results import read_results
from trusttrace.research.run import measure_company
from trusttrace.research.statistics import difference

URL = "/research/experiments"


@pytest.fixture(scope="module")
def measured():
    """One company with the losses that the protocol fixed, so the evaluation knows what must come out."""
    settings = Settings(companies=1, lost_events=15, lost_traces=30, lost_approvals=5)
    return settings, json.loads(json.dumps(run(settings, read_results())))


def test_an_experiment_repeats_the_published_numbers(measured):
    settings, result = measured
    assert settings.published_as == "damaged" and result["matches_published"] is True
    assert result["change"]["graph"]["links_recall"]["mean"] < 0  # missing records hide links


def test_the_comparison_is_controlled(measured):
    """Both sides are measured with the same alert lines, so nothing but the missing records differs."""
    settings, result = measured
    lines = read_results()["setup"]["alert_lines"]["damaged"]
    whole = measure_company(("random", 1, lines, None))
    for a in APPROACHES:
        for m in COMPARED:
            assert result["change"][a][m] == difference(result["companies"]["approaches"][a][m], [whole["approaches"][a][m]])
    assert settings.measurements == 2 and Settings(companies=4).measurements == 4


def test_the_report_holds_the_setup_the_numbers_and_the_way_to_repeat_it(measured):
    settings, result = measured
    text = render({"id": 4, "at": "2026-12-01T09:00:00+00:00", "by": "ana", "settings": vars(settings), "result": result,
                   "fingerprint": "f" * 64})
    assert "Run by ana on 2026-12-01 09:00 UTC." in text and "Every value equals the published one" in text
    assert "15% of the log lines, 30% of the trace ids and 5% of the approvals" in text
    assert "--companies 1 --lost-events 15 --lost-traces 30 --lost-approvals 5" in text
    assert "number 1." in text and "% (" not in text  # one company has no interval
    assert "does not replace the evaluation" in text and "What the missing records changed" in text


@pytest.mark.parametrize("wrong", [
    {"companies": 0}, {"companies": 6}, {"first": 0}, {"first": 1000, "companies": 2}, {"first": 1001}, {"lost_events": 91},
    {"lost_approvals": -1}, {"problems": "real"}])
def test_impossible_settings_are_refused(wrong):
    with pytest.raises(ValueError):
        Settings(**wrong)


def test_the_limits_themselves_are_allowed():
    assert Settings(first=1000, companies=1, lost_events=90, lost_traces=90, lost_approvals=90).seeds == (1000,)
    assert Settings(first=996, companies=5).seeds[-1] == 1000


def test_only_the_same_settings_count_as_published():
    assert Settings().published_as == "random" and Settings(problems="company").published_as == "company"
    assert Settings(lost_events=15).published_as is None
    assert Settings(problems="company", lost_events=15, lost_traces=30, lost_approvals=5).published_as is None
    assert Settings(first=29, companies=2).was_published() and not Settings(first=30, companies=2).was_published()


def finished(api, wait=60):
    for _ in range(wait * 10):
        if not (seen := api.viewer.get(URL).json())["running"]:
            return seen
        time.sleep(0.1)
    raise AssertionError("the experiment did not end")


def test_from_the_button_to_the_report(running):
    """The real thing, with a real second process."""
    begun = running.analyst.post(URL, json={"companies": 1, "first": 2})
    assert begun.status_code == 202 and begun.json()["of"] == 1
    assert running.analyst.post(URL, json={"companies": 1}).status_code == 409
    seen = finished(running)
    assert seen["problem"] is None and seen["done"][0]["by"] == "analyst" and seen["done"][0]["same_code"]
    id = seen["done"][0]["id"]
    assert running.viewer.get(f"{URL}/{id}").json()["result"]["matches_published"] is True
    report = running.viewer.get(f"{URL}/{id}/report")
    assert f"trusttrace-experiment-{id}.md" in report.headers["content-disposition"] and "## Repeat it" in report.text
    assert running.viewer.get(f"{URL}/999").status_code == running.viewer.get(f"{URL}/999/report").status_code == 404


def test_who_may_do_what(running):
    assert running.stranger.get(URL).status_code == 401 and running.viewer.post(URL, json={}).status_code == 403
    for wrong in ({"companies": 9}, {"first": 999, "companies": 5}, {"lost_events": 100}, {"command": "x"}):
        assert running.analyst.post(URL, json=wrong).status_code == 422


def test_a_failure_is_shown_and_nothing_is_stored(api, monkeypatch):
    def broken(self, settings):
        raise RuntimeError("no such luck")
    monkeypatch.setattr(endpoint.Bench, "_measure", broken)
    assert api.analyst.post(URL, json={}).status_code == 202
    seen = finished(api)
    assert "did not finish" in seen["problem"] and seen["done"] == [] and "luck" not in json.dumps(seen)


def test_finished_experiments_cannot_be_changed_or_deleted(api, monkeypatch, measured):
    monkeypatch.setattr(endpoint.Bench, "_measure", lambda self, settings: measured[1])
    api.analyst.post(URL, json={"companies": 1})
    assert len(finished(api)["done"]) == 1
    for change in ("DELETE FROM experiments", 'UPDATE experiments SET "by" = \'x\''):
        with pytest.raises(sa.exc.DBAPIError, match="append-only"), api.db.begin() as conn:
            conn.execute(sa.text(change))


def test_the_second_process_gets_no_passwords(monkeypatch):
    seen = {}

    class Fake:
        returncode = 0
        stdout = ['{"done": 1, "of": 1}\n', '{"result": {"x": 1}}\n']

        def __init__(self, command, env, **_):
            seen.update(command=command, env=env)

        def wait(self):
            return 0

        def poll(self):
            return 0
    monkeypatch.setattr(endpoint.subprocess, "Popen", Fake)
    monkeypatch.setenv("TRUSTTRACE_JWT_SECRET", "secret")
    monkeypatch.setenv("TRUSTTRACE_DATABASE_URL", "secret")
    bench = endpoint.Bench(None)
    bench.running = {}
    assert bench._measure(Settings()) == {"x": 1} and bench.running == {"done": 1, "of": 1}
    assert "secret" not in str(seen) and seen["command"][0] == sys.executable


def test_the_engines_never_load_the_right_answers():
    """Checked in a fresh process: other tests load the generator, and then it would be there for everybody."""
    code = ("import sys, pkgutil, importlib, trusttrace.engine as e, trusttrace.assistant as a\n"
            "import trusttrace.research.experiments\n"
            "for package in (e, a):\n"
            "    for m in pkgutil.iter_modules(package.__path__, package.__name__ + '.'): importlib.import_module(m.name)\n"
            "print([m for m in sys.modules if m.startswith('trusttrace.synth') or m.endswith(('.datasets', '.measures'))])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_a_downloaded_experiment_can_be_checked(tmp_path, measured):
    settings, result = measured
    folder = Path(__file__).resolve().parents[1]
    codes = []
    for name, value in (("right", result), ("wrong", {**result, "matches_published": None})):
        file = tmp_path / f"{name}.json"
        file.write_text(json.dumps({"settings": vars(settings), "result": value}), encoding="utf-8")
        codes.append(subprocess.Popen([sys.executable, "-m", "trusttrace.research.experiment_run", "--check", str(file)],
                                      cwd=folder, stdout=subprocess.DEVNULL))
    assert [c.wait() for c in codes] == [0, 1]
