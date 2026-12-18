"""Money amounts are validated; an explicitly passed budget is the one enforced."""

import math

import pytest

from storytold_video.config_model import BudgetMode
from storytold_video.tools.cost_tracker import BudgetExceededError, CostTracker


def _cap(ledger, budget=None, **kw):
    return CostTracker(
        budget_total_usd=budget,
        mode=BudgetMode.CAP,
        cost_log_path=ledger,
        single_action_approval_usd=100,
        require_approval_for_new_paid_tool=False,
        **kw,
    )


@pytest.mark.parametrize("amount", [-100, math.nan, math.inf, "1.0", True])
def test_estimates_and_actuals_must_be_finite_and_non_negative(tmp_path, amount):
    tracker = _cap(tmp_path / "cost_log.json", budget=1.0)
    with pytest.raises(ValueError):
        tracker.estimate("gen", "image", amount)
    entry = tracker.estimate("gen", "image", 0.1)
    tracker.reserve(entry)
    with pytest.raises(ValueError):
        tracker.reconcile(entry, amount)


def test_a_lowered_budget_is_enforced_over_the_ledger(tmp_path):
    ledger = tmp_path / "cost_log.json"
    _cap(ledger, budget=10.0).approve_tool("gen")
    tracker = _cap(ledger, budget=2.0)
    entry = tracker.estimate("gen", "video", 5.0)
    with pytest.raises(BudgetExceededError):
        tracker.reserve(entry)
    assert tracker.budget_total_usd == 2.0


def test_without_a_budget_the_ledger_budget_applies(tmp_path):
    ledger = tmp_path / "cost_log.json"
    _cap(ledger, budget=3.0).approve_tool("gen")
    assert _cap(ledger).budget_total_usd == 3.0


def test_a_reservation_that_exactly_fits_is_accepted(tmp_path):
    tracker = _cap(tmp_path / "cost_log.json", budget=1.0, reserve_pct=0.10)
    for amount in (0.1, 0.2, 0.3):
        entry = tracker.estimate("gen", "image", amount)
        tracker.reserve(entry)
        tracker.reconcile(entry, amount)
    last = tracker.estimate("gen", "image", 0.3)
    tracker.reserve(last)  # 1.0 - 0.6 spent - 0.1 holdback = 0.3 usable
