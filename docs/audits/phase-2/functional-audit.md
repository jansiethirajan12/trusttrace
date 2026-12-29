# Functional audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** everything the project brief asks of rehearsal, containment, drift and debt. **Method:** compare with the brief, then test
through the API, with hand-made companies, and [in a browser](frontend-audit.md).

| The brief asks for | Before Phase 2 | Now | Test |
|---|---|---|---|
| Direct and indirect systems, data, identities, critical services | Present | Same | `test_rehearse_and_contain.py` |
| Downstream dependencies | Missing | Followed backwards through declared dependencies | `test_response.py` "downstream" |
| Potential containment points | Missing | The positions that every route passes | "containment points", against a plain search |
| Configurable attack rules | Missing | Five of six rules can be switched off for one rehearsal | "fewer tricks" |
| Rotating a credential | Offered, but looked useless in every case (P2-004) | Works against a stolen credential, and warns who else uses it | `p2_004`, `p2_005` |
| Seven kinds of fixes, before and after | Present | Same; both sides are counted alike (P2-006) | `p2_006` |
| Workflows and business services that would suffer | Workflows only | Both | "business service" |
| Smallest effective fix | Missed pairs that only help together (P2-008) | Finds them | `p2_008` |
| Shortest, highest-impact, highest-privilege, least monitored and third-party routes | Present | Same, also when the list of routes is cut (P2-007) | `p2_007` |
| Drift with evidence, weekly history, timeline | A solved problem vanished from the past (P2-001) | It stays, with the day it was solved | `p2_001` |
| Trust debt: how it grew, compounds and shrinks | Only today's sum in the API, no screen | History, projection, kinds, identities, combinations, solved problems, own screen | `test_debt_adds_up_from_every_side` |

## All tests, on the final code

| What | Result |
|---|---|
| Backend, with SQLite, PostgreSQL 17 and the policy server | 984 passed |
| Website | 79 passed |
| Browser walkthrough of the running system | 19 of 19 steps passed |

## Breaking the code on purpose
Three samples of 100 changes each, from 323 possible ones:

| Run | Noticed |
|---|---|
| [First](evidence/mutation-first-run.txt) | 72 |
| [Second](evidence/mutation-second-run.txt), after new tests | 74 |
| [Third](evidence/mutation-third-run.txt), after more tests | 84 |

The samples differ, so part of the difference is luck. The changes that nobody noticed were read one by one. Most of the last 16 alter
a default value, or a limit by one where the result stays the same. This was run before the fix of P2-009.
