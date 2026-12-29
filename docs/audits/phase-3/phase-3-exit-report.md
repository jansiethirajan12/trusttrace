# Phase 3 exit report

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.
**Method:** the project brief gives no gate for Phase 3. These criteria were taken from what it asks of these parts. Each was judged on the final
code, by the evidence named beside it.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | A plan shows everything it opens and closes | **pass** | P3-006, [research validation](research-validation.md) |
| 2 | Joint effects of several projects are found and explained | **pass** | [Picture](screenshots/21-projects-together.png) |
| 3 | A finding states what is observed, simulated, recommended, and its business impact | **pass** | [Picture](screenshots/23-business-impact.png) |
| 4 | An altered package is noticed without access to TrustTrace | **pass**, within the stated limit | P3-004, P3-005, P3-009 |
| 5 | The assistant does not present inventions as facts | **pass** for what the checker covers | P3-001 to P3-003; open: P3-008 |
| 6 | Controlled experiments can be run, repeated and exported | **pass** | [Picture](screenshots/25-own-experiment.png) |
| 7 | No made-up result: numbers come from a run, or the screen says "pending" | **pass** | `test_api_research.py`, `test_experiments.py` |
| 8 | Nothing changes a real system | **pass** | [Security audit](security-audit.md) |
| 9 | Phases 1 and 2 still work | **pass** | Their tests and browser steps ran again |
| 10 | Automated tests pass | **pass** | 1,115 backend; 89 website; 24 browser steps |
| 11 | Critical and High defects are resolved | **pass** | One High, fixed and retested, [register](findings-register.md) |
| 12 | The system starts from its containers | **pass** | Built from the final code and started for the walkthrough |

## Decision
**Phase 3 passes** as a research prototype on made-up data, run on one computer. As before, it is **not** released for real company data or for
several people.

## What did not go well
- The most important promise of the assistant, never to invent an incident, had a hole since the assistant was built, and all its tests were green.
- In the first mutation run 35 of 100 deliberate mistakes went unnoticed.
- No language model was used in this audit, so nobody knows how often one would be stopped, or would slip through.
- The criteria were written by the project itself, after the building had begun.
