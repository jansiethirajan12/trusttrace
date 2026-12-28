# Lesson 5: Trust drift and trust debt

**Files:** `engine/drift.py`, `engine/history.py`, `engine/debt.py`, `watch.py`

The first four lessons ask "what is wrong today?". This one asks "how did it get this way, and what does waiting cost?".

From the `backend` folder:

```powershell
.venv\Scripts\python -m trusttrace.watch
```

## Drift: what happens
1. Every deviation from what was approved becomes a **signal**: a start date, a size and its evidence.
2. The score on any date uses only the signals active on that date. That is why history needs no extra logic.

| Dimension | Example |
|---|---|
| permission | An unapproved right given directly |
| delegation | An unapproved right inherited from another identity |
| behaviour | An unapproved right actually used (fades after 30 days) |
| ownership | No owner, or a new owner nobody approved |
| lifecycle | An expired credential, or an account outliving its application |
| dependency | An undeclared link to another identity, scaled by confidence |

## The arithmetic
Each dimension gives `weight x amount / (amount + half)`. Early changes count most, then it levels off.

With 20 points of permission drift: `0.6 x 20 / (20 + 20) = 0.30`. With no owner: `0.4 x 1 / (1 + 1) = 0.20`.

Combined: `1 - (1 - 0.30) x (1 - 0.20) = 0.44`, so the score is 44. Adding would give 50, but adding could also pass 100.
`test_score_arithmetic_by_hand` checks exactly this sum.

## Gradual or sudden?
- `ledger-sweeper` jumps from 0 to over 60 in a week: **sudden**.
- `batch-runner-03` gains one small permission every three weeks. No single week looks alarming, yet it ends just as high: **gradual**.

A tool that only looks for big changes would miss the second one.

## Trust debt: what happens
Every unresolved problem has points, and they grow 5% a month. Different kinds of problem on one identity cost 25% more
each, because they hide one another: nobody reviews the permissions of an account nobody owns.

Debt uses the *same signals* as drift, so the two can never disagree about the facts.

## Do small problems add up?
`batch-runner-03` has seven minor permissions. The worst one alone exposes 4; together they expose 8.
That is one planted example. It shows the effect can happen, not how common it is.

## What this cannot do
- `campaign-writer` reading payroll scores only about 21, below the alert line of 30. One serious permission can look small.
  The weights were not adjusted to hide this.
- We do not know *when* `batch-runner-03` lost its owner, so that signal counts from its creation.
- If a permission was removed in the past, old scores do not show it.
- Drift and debt points are this project's own measures, not a standard and not a probability.

## A bug worth learning from
The first history chart showed `build-08` raising an alert *before* it had its admin right. The engine was correct; the
generator was letting identities use permissions they did not have yet. Plotting results over time exposed what 90 passing
tests had not. There is a test for it now.

## Try it
In `config.py`, change `drift_sudden_step` from 20 to 3. What happens to `batch-runner-03`, and why does 10 change nothing?
Change it back after.

## Can you explain it?
Why does an unapproved *use* fade after 30 days, while an unapproved *permission* does not?
