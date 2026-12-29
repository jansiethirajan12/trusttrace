# Functional audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** the ten required scenarios and all planted problems. **Method:** each scenario runs through the API with a login, on SQLite
and on PostgreSQL (`backend/tests/audit/test_functional.py`), and the main ones again [in a browser](frontend-audit.md).

| Id | Scenario | Expected, and what came out | Result | Test; earlier defects |
|---|---|---|---|---|
| D-01 | Discover an unregistered agent | `agent:ledger-sweeper` found from logs, marked as unregistered | pass | `d01` |
| D-02 | Detect a missing owner | Exactly the planted ownerless identities | pass | `d02` |
| D-03 | Identify excessive delegated permission | Exactly the planted delegations | pass | `d03` |
| D-04 | Reconstruct an agent's lineage | Person, orchestrator, assistant, sweeper, and where approval ends | pass | `d04` |
| D-05 | Identify an unexpected application connection | Exactly the planted connections | pass | `d05` |
| D-06 | Detect a circular delegation | growth-lead and segment-finder, with both records | pass | `d06`; P1-022, P1-012 |
| D-07 | Identify a dormant credential | Exactly the planted credentials | pass | `d07` |
| D-08 | Calculate effective permissions | As worked out by hand, direct and inherited | pass | `d08`; P1-001, P1-002, P1-015 |
| D-09 | Compare historical and present states | New agent and new power since 1 September | pass | `d09`; P1-013 |
| D-10 | Trace every finding to its evidence | Every cited id opens | pass | `d10`; P1-011 |

Evidence for all ten: the test run below, and the [walkthrough](evidence/frontend-walkthrough.txt).

## All tests, on the final code

| What | Result |
|---|---|
| Backend, with SQLite, PostgreSQL 17 and the policy server | 902 passed, none failed, none skipped |
| Website | 73 passed |
| Browser walkthrough of the running system | 15 of 15 steps passed |

## Second, independent pass

| Method | Result |
|---|---|
| **Rules that must hold for every company**, checked on random companies, partly against a second, deliberately simple program | Found P1-014, P1-015 and P1-033, which all other tests had missed |
| **Breaking the code on purpose** (mutation) | First: 90 of 120 changes noticed. After new tests, with other changes: 86 of 100 |
| **Limits and hostile input** | Found P1-016 to P1-019 |

The unnoticed changes were read one by one. Tests were added for those that change a result that matters ([first run](evidence/mutation-first-run.txt),
[second run](evidence/mutation-second-run.txt)). The others change wording, or a limit by one where the result stays the same.

## Limitations
- P1-033 was found only in the last full run. More like it may exist: random search finds mistakes, it never proves that none are left.
- Mutation testing covered a sample of the core, and was not repeated after the fix of P1-033.
