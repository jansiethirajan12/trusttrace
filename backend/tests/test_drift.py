from datetime import UTC, datetime, timedelta

from trusttrace.config import Config
from trusttrace.engine.drift import Signal, collect_signals, score_at

T = datetime(2026, 1, 1, tzinfo=UTC)
DAY = timedelta(days=1)


def signal(dimension="permission", key="k", amount=20.0, start=T, end=None) -> Signal:
    return Signal("x", dimension, "test", key, amount, start, end, "", ("ev",))


def test_score_arithmetic_by_hand():
    # permission: 0.6 x 20 / (20 + 20) = 0.30     ownership: 0.4 x 1 / (1 + 1) = 0.20
    s = score_at([signal(), signal("ownership", amount=1)], T)
    assert s.parts == {"permission": 30.0, "ownership": 20.0}
    assert s.score == 44.0  # 1 - 0.7 x 0.8


def test_no_signals_means_no_drift():
    assert score_at([], T).score == 0


def test_repeating_one_action_is_not_many_problems():
    once, often = [signal("behaviour")], [signal("behaviour", start=T - n * DAY) for n in range(9)]
    assert score_at(once, T).score == score_at(often, T).score


def test_signals_count_only_while_active():
    s = [signal(start=T, end=T + 30 * DAY)]
    assert score_at(s, T - DAY).score == 0
    assert score_at(s, T).score > 0
    assert score_at(s, T + 30 * DAY).score == 0


def test_weights_are_configurable():
    louder = Config(drift_weight={**Config().drift_weight, "permission": 0.9})
    assert score_at([signal()], T, louder).score > score_at([signal()], T).score


def test_finds_every_planted_drift_with_the_right_start(company):
    _, truth, found = company
    signals = collect_signals(found)
    # Undeclared links are guesses about pairs, so they are left out of this exact comparison
    onset = {i: min(s.start for s in ss if s.dimension != "dependency")
             for i, ss in signals.items() if any(s.dimension != "dependency" for s in ss)}
    assert onset.keys() == truth.drift_onset.keys()
    late = {i for i in onset if onset[i] != truth.drift_onset[i]}
    # The registry cannot say when batch-runner-03 lost its owner, so that signal dates from creation
    assert late == {"wl:batch-runner-03"}


def test_approved_owner_change_is_not_flagged(company):
    signals = collect_signals(company[2])
    assert "machine:gateway-1" not in signals
    assert [s.kind for s in signals["machine:gateway-2"]] == ["ungoverned-owner-change"]


def test_every_signal_has_evidence(company):
    assert all(s.evidence and s.detail for ss in collect_signals(company[2]).values() for s in ss)
