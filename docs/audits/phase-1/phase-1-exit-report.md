# Phase 1 exit report

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.
**Method:** each criterion was judged on the final code, by the evidence named beside it. A failed one would stay visible here.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Synthetic data generation works | **pass** | [Functional audit](functional-audit.md); also through the API |
| 2 | The trust graph works | **pass** | No invalid or duplicate connection in 40 companies, [research validation](research-validation.md) |
| 3 | Discovery works against the planted cases | **pass** | 620 of 620 on complete records; 606 of 620 on damaged ones |
| 4 | Authority DNA is correct | **pass** | 120 of 120 routes on complete records, 113 of 120 on damaged ones; compared with a second program |
| 5 | Attenuation analysis works | **pass** | D-03; found and fixed: P1-002, P1-033 |
| 6 | Effective permissions pass their tests | **pass** | D-08, and random companies against a second program |
| 7 | Findings have traceable evidence | **pass** | D-10 |
| 8 | Historical comparison works | **pass** | D-09, [picture](screenshots/12-snapshot-comparison.png) |
| 9 | Core investigations work in the website from end to end | **pass** | [Frontend audit](frontend-audit.md) |
| 10 | Automated tests pass | **pass** | 902 backend, 73 website, 15 browser steps; none skipped |
| 11 | Critical and High defects are resolved | **pass** | No Critical one; all 6 High ones fixed and retested, [register](findings-register.md) |
| 12 | Security audit complete | **pass** | [Security audit](security-audit.md); not a penetration test |
| 13 | Data integrity audit complete | **pass** | [Evidence integrity audit](evidence-integrity-audit.md), with a deliberate change |
| 14 | Research evaluation complete | **pass** | [Research validation](research-validation.md), [evaluation](../../research/evaluation.md) |
| 15 | Deployment instructions verified | **pass** | [Deployment audit](deployment-audit.md), from a clean copy |

## Decision
**Phase 1 passes its gate** as a research prototype on made-up data, run on one computer.

It is **not** released for real company data or for use by several people. That would first need, at least, HTTPS and request limits
(P1-025) and an audit by somebody who did not build it.

## What did not go well
- The first question after a start takes 221 ms. The target was 200 ms.
- With incomplete records, one in five reported problems is wrong (P1-024).
- Research claim H3 is not supported.
- A Medium defect (P1-033) appeared only in the last full test run. Assume that there are more.
- All answers were planted by the project itself. The gate says "it does what we meant", not "it works in a real company".
