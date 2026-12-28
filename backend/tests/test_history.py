from datetime import UTC, datetime, timedelta

from trusttrace.engine.drift import Signal, collect_signals
from trusttrace.engine.history import drift_history, timeline
from trusttrace.synth.generator import START

T = datetime(2026, 1, 1, tzinfo=UTC)
WEEK = timedelta(days=7)


def signal(week: int, amount: float, dimension: str = "permission", key: str = "") -> Signal:
    return Signal("x", dimension, "test", key or f"k{week}{dimension}", amount, T + week * WEEK, None, "", ("ev",))


def pattern(*signals: Signal) -> str:
    return drift_history("x", list(signals), T, T + 12 * WEEK).pattern


def test_patterns():
    assert pattern(signal(5, 2)) == "quiet"
    assert pattern(signal(-3, 60)) == "standing"
    assert pattern(signal(5, 60)) == "sudden"
    assert pattern(*[signal(w, 6) for w in range(1, 10)]) == "gradual"


def test_modest_parts_can_be_serious_together():
    h = drift_history("x", [signal(1, 10), signal(2, 1, "ownership"), signal(3, 0.9, "dependency")], T, T + 5 * WEEK)
    assert h.combined_only
    assert h.now.score >= 30 > max(h.now.parts.values())


def test_history_ends_now_and_is_in_order():
    h = drift_history("x", [], T, T + 10 * timedelta(days=3))
    assert h.points[-1][0] == T + timedelta(days=30)
    assert [t for t, _ in h.points] == sorted(t for t, _ in h.points)


def test_slow_accumulation_is_recognised_as_gradual(company):
    world, _, found = company
    signals = collect_signals(found)["wl:batch-runner-03"]
    h = drift_history("wl:batch-runner-03", signals, START, world.now)
    assert h.pattern == "gradual" and h.largest_step < 20


def test_no_alert_comes_before_its_cause(company):
    world, truth, found = company
    for who, signals in collect_signals(found).items():
        h = drift_history(who, signals, START, world.now)
        if h.first_alert:
            assert who in truth.drift_onset and h.first_alert >= min(truth.drift_onset[who], START)


def test_timeline_lists_each_problem_once(company):
    items = timeline(collect_signals(company[2])["wl:batch-runner-03"])
    assert len({(s.kind, s.key) for s in items}) == len(items) > 5
    assert [s.start for s in items] == sorted(s.start for s in items)
