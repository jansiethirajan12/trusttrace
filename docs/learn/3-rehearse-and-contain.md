# Lesson 3: Rehearse and Contain

**Files:** `engine/attack.py`, `engine/remediation.py`

## Rehearse: what happens
We draw a map of attacker positions. Each arrow is a named rule. For example:

```
control ledger-sweeper
  -> admin on payments-core       (use-permission)
  -> control svc:payments-core    (runtime-takeover: an admin controls the account the app runs as)
  -> read customer-ledger         (use-permission)
```

The agent has no direct access to customer data, yet it can reach it. That gap is the point of the feature.
A path means *the permissions allow it*, not that an exploit exists.

## Contain: what happens
For each possible fix: copy the company, apply the fix, rehearse again, compare.

| Fix | Exposure removed | Breaks |
|---|---|---|
| Disable the agent | 100% | The nightly job |
| Remove the delegation | 100% | The nightly job |
| Revoke admin from the agent | 75% | Nothing known |
| **Revoke admin from `reconcile-assistant`** | 75% | Nothing known, and it also removes the parent's unapproved admin |

## Why it is built this way
- **How do we know what breaks?** Documented workflows, plus anything used on 4 or more different days.
  The nightly job was never documented, which is exactly how real outages happen.
- **How is the winner chosen?** First break nothing, then remove the most exposure, then clean up the most unapproved authority.
- **Why not 100%?** The agent really needs to write reports, and that carries some risk. The tool shows it instead of hiding it.
- **What if nothing is safe?** It returns the least disruptive fix marked as not safe, for a person to decide.
- **Why does rotating the credential remove 0%?** A hijacked agent simply uses its new credential.

## Try it
In `config.py`, set `recurring_days` to 100. Now undocumented work does not count. What does the engine recommend, and why is that dangerous? Change it back after.

## Can you explain it?
Why is fixing the parent better than fixing the agent, when both remove 75%?
