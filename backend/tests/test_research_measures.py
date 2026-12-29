import pytest

from trusttrace.config import Config
from trusttrace.research.approaches import ALL, Graph
from trusttrace.research.datasets import make_case
from trusttrace.research.measures import _found, alert_quality, healthy, weekly_scores
from trusttrace.research.run import _copies, judge
from trusttrace.research.statistics import difference, lowest_line, summary

CFG = Config()


@pytest.fixture(scope="module")
def case():
    return make_case("random", 1001)


def test_precision_and_recall_by_hand():
    assert _found({"a", "b", "c", "d"}, {"a", "b", "x"}) == (0.5, 2 / 3)
    assert _found(set(), {"a"}) == (None, 0)  # reporting nothing has no precision, rather than a perfect one


def test_summary_by_hand():
    s = summary([1.0, 2.0, 3.0, None])
    assert (s["mean"], s["n"]) == (2.0, 3) and 1 <= s["low"] < 2 < s["high"] <= 3
    assert summary([5.0] * 9) == {"mean": 5.0, "low": 5.0, "high": 5.0, "n": 9}
    assert summary([None])["mean"] is None


def test_differences_are_paired():
    assert difference([1.0, 5.0], [0.0, 4.0]) == {"mean": 1.0, "low": 1.0, "high": 1.0, "n": 2}


def test_the_lowest_line_within_the_limit_is_chosen():
    assert lowest_line({1: 0.5, 2: 0.05, 3: 0.01, 4: 0}, 0.05) == 2
    assert lowest_line({1: 0.01, 2: 0.2, 3: 0}, 0.05) == 3  # it must also hold at every higher line
    with pytest.raises(ValueError):
        lowest_line({1: 0.5}, 0.05)


def test_alerts_are_counted_by_hand(case):
    """An alert line nobody can reach gives no alerts, and one at zero alerts for everyone who has a score."""
    names = [a.name for a in ALL]
    scores = weekly_scores(case, CFG)
    none = alert_quality(case, scores, dict.fromkeys(names, 1e9))
    assert all(r["alerts_recall"] == r["false_alarm_rate"] == 0 and r["delay_days"] > 0 for r in none.values())
    most = alert_quality(case, scores, dict.fromkeys(names, 0.0))
    assert all(r["alerts_recall"] > 0.5 and r["delay_days"] < none[n]["delay_days"] for n, r in most.items())
    assert not healthy(case) & case.truth.drift_onset.keys()


def fake(temporal: float, static: float, fix: float, removed: float) -> dict:
    """30 companies per dataset in which every company has the same values."""
    def same(**values):
        return {k: [v] * 30 for k, v in values.items()}
    a = {n: same(links_recall=x, inflation_recall=x, gradual_delay_days=x)
         for n, x in (("static", static), ("graph", temporal), ("temporal", temporal))}
    c = {"disable": same(disruption=5.0, reduction=1.0), "recommended": same(disruption=fix, reduction=removed)}
    return {"approaches": a, "containment": c}


def test_verdicts_follow_the_rules_and_can_go_against_us():
    better, worse = fake(0.9, 0.4, 1.0, 0.9), fake(0.4, 0.9, 1.0, 0.7)
    assert [h["verdict"] for h in judge({"random": better, "damaged": better})] == [
        "supported", "supported", "not supported", "supported"]  # here 'temporal' takes longer, so H3 fails
    assert [h["verdict"] for h in judge({"random": worse, "damaged": worse})] == [
        "not supported", "not supported", "supported", "not supported"]  # H4: too little exposure removed
    assert {h["verdict"] for h in judge({"random": better, "damaged": worse})} == {"mixed"}


def test_a_copied_company_grows_and_stays_connected(case):
    twice = _copies(case.reality, 2)
    assert len(twice.nodes) == 2 * len(case.reality.nodes) and len(twice.events) == 2 * len(case.reality.events)
    one, two = Graph(case.reality, CFG), Graph(twice, CFG)
    assert len(two.inflated()) == 2 * len(one.inflated())
