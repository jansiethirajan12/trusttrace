# Phase 2 exit report

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.
**Method:** the project brief gives no gate for Phase 2. These criteria were taken from what it asks of these four parts. Each was judged
on the final code, by the evidence named beside it.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | A rehearsal shows everything the brief lists | **pass** | [Functional audit](functional-audit.md) |
| 2 | What can be reached agrees with a second program | **pass** | [Research validation](research-validation.md) |
| 3 | Attack rules can be changed, and the answer says which were used | **pass** | [Picture](screenshots/20-stolen-credential.png) |
| 4 | A simulated route is never presented as a proven weakness | **pass** | Stated in the API answer and on the screen |
| 5 | Fixes show gain, broken work and disrupted services | **pass** | [Picture](screenshots/19-containment.png) |
| 6 | The recommended fix is as good as the best harmless combination of up to three | **pass** | 54 of 54, on made-up companies |
| 7 | Drift has evidence, a history and a timeline, solved problems included | **pass** | P2-001, [picture](screenshots/14-drift-solved.png) |
| 8 | Trust debt shows how it grows and shrinks, and what to solve first | **pass** | [Picture](screenshots/15-trust-debt.png) |
| 9 | Nothing changes a real system | **pass** | [Security audit](security-audit.md) |
| 10 | Phase 1 still works | **pass** | Its tests and all its browser steps ran again |
| 11 | Automated tests pass | **pass** | 984 backend; 79 website; 19 browser steps |
| 12 | Critical and High defects are resolved | **pass** | One High, fixed and retested, [register](findings-register.md) |
| 13 | The system starts from its containers | **pass** | Built from the final code and started for the walkthrough. Failure and restart were tested in Phase 1, not again |

## Decision
**Phase 2 passes** as a research prototype on made-up data, run on one computer. As after Phase 1, it is **not** released for real company
data or for several people.

## What did not go well
- The most serious defect (P2-009) appeared only at the very end, in a deep run of random log lines. Assume that there are more.
- In 78 of 132 rehearsals there is no fix that leaves all work untouched.
- Research claim H3 is still not supported.
- The criteria were written by the project itself, after the building had begun.
