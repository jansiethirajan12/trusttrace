# Lesson 2: Authority DNA

**File:** `engine/authority.py`

## What happens
Start with permissions given directly. Then push them down every delegation, again and again, until nothing changes.
The result is each identity's *effective* authority, plus the route each permission took.

```
Mara -> ops-orchestrator -> reconcile-assistant -> ledger-sweeper
        approved            NO APPROVAL           NO APPROVAL
```

Admin was approved for the orchestrator. The orchestrator passes *everything* to the assistant (`passthrough`), and
the assistant put admin into the token it issued. No single step looks dramatic; the chain is the problem.

## Why it is built this way
- **Why repeat until stable?** Chains can be any length, and may even form a loop. Each identity can gain each
  permission only once, so it always stops.
- **Why remember the route?** "It has admin" is not useful. "It got admin here, and approval was lost there" tells you what to fix.

## Authority Inflation
The share of an identity's authority that nobody approved.
Each permission weighs *action strength x resource sensitivity*:

| Permission | Sum | Weight |
|---|---|---|
| payments-core admin | 8 x 5 | 40 |
| report-store write | 3 x 2 | 6 |
| payments-core read | 1 x 5 | 5 |

None is approved for `ledger-sweeper`, so inflation is 51 / 51 = 100%. The weights are our own choice, in `config.py`.

## Try it
In `config.py`, change the admin weight from 8 to 4. Which numbers move in the demo? Does the recommendation? Change it back after.

## Can you explain it?
What is the difference between a permission being *granted*, *effective* and *approved*?
