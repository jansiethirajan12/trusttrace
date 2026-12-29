import pytest

from trusttrace.api import research as endpoint
from trusttrace.research.results import read_results


@pytest.fixture(scope="module")
def stored():
    return read_results()


def test_the_api_hands_out_the_results_to_people_who_are_logged_in(running, stored):
    assert running.stranger.get("/research").status_code == 401
    answer = running.viewer.get("/research").json()
    assert answer["state"] == "current" and answer["summary"] == stored["summary"]


@pytest.mark.parametrize(("results", "state"), [(None, "pending"), ("old", "outdated")])
def test_missing_and_old_results_are_called_that(monkeypatch, stored, results, state):
    monkeypatch.setattr(endpoint, "read_results", lambda: results and {**stored, "fingerprint": results})
    endpoint._answer.cache_clear()
    try:
        assert endpoint._answer()["state"] == state
        assert results or endpoint._answer() == {"state": "pending"}
    finally:
        endpoint._answer.cache_clear()
