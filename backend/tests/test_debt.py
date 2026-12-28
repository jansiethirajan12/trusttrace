from datetime import UTC, datetime, timedelta

import pytest

from trusttrace.config import Config
from trusttrace.engine.debt import DebtItem, TrustDebt, build_debt, risky_combinations
from trusttrace.engine.drift import collect_signals

T = datetime(2026, 1, 1, tzinfo=UTC)
MONTH = timedelta(days=30)


def item(kind="no-owner", key="k", points=10.0, opened=T) -> DebtItem:
    return DebtItem("x", kind, key, points, opened, "", ("ev",))


@pytest.fixture(scope="module")
def debt(company):
    return build_debt(company[2], collect_signals(company[2]))


def test_interest_by_hand():
    d = TrustDebt([item()])
    assert d.total(T - MONTH) == 0
    assert d.total(T) == 10
    assert d.total(T + 2 * MONTH) == 11.0  # 10 x 1.05^2 = 11.025


def test_interest_stops_growing():
    d = TrustDebt([item()])
    assert d.total(T + 24 * MONTH) == d.total(T + 60 * MONTH)


def test_different_problems_on_one_identity_compound():
    assert TrustDebt([item(), item("dormant-credential", "c")]).total(T) == 25  # (10 + 10) x 1.25
    assert TrustDebt([item(), item(key="other")]).total(T) == 20  # same kind: no extra cost


def test_payoff_includes_the_combination_cost():
    best = TrustDebt([item(), item("dormant-credential", "c", 2)]).payoffs(T)[0]
    assert best.item.kind == "no-owner" and best.saves == 13  # 12 x 1.25 - 2


def test_paying_off_everything_leaves_nothing(company, debt):
    now = company[0].now
    assert debt.total(now) > 0
    assert TrustDebt([]).total(now) == 0


def test_untouched_debt_only_grows(company, debt):
    now = company[0].now
    totals = [debt.total(now - n * MONTH) for n in range(5, -1, -1)]
    assert totals == sorted(totals)


def test_every_item_has_evidence(debt):
    assert debt.items and all(i.evidence and i.detail and i.points > 0 for i in debt.items)


def test_small_permissions_combine_into_real_exposure(company, debt):
    combos = {c.identity: c for c in risky_combinations(company[2].world, debt)}
    c = combos["wl:batch-runner-03"]
    assert c.together > c.worst_alone
    assert all(i.points <= Config().low_severity for i in c.items)
