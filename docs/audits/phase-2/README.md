# Phase 2 audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** breach rehearsal, containment, trust drift and trust debt: engines, API and screens. The core was the subject of
[Phase 1](../phase-1/README.md). **Data:** only the fictional company Halden Freight.

| Report | Question |
|---|---|
| [Functional](functional-audit.md) | Does it do what it promises? |
| [Research validation](research-validation.md) | How good are its answers, compared with a second calculation? |
| [Security](security-audit.md) | Can it be misused or misled? |
| [Frontend usability](frontend-audit.md) | Can a person work with it? |
| [Findings register](findings-register.md) | What was wrong, and what still is? |
| [Exit report](phase-2-exit-report.md) | Is Phase 2 finished? |

How the engines work is described in the [architecture](../../architecture/architecture.md). Raw results are in [evidence](evidence),
pictures in [screenshots](screenshots).

**In short:** nine defects were fixed, one of them High. Five findings are open, one Medium, three Low and one Informational.

## What this audit is not
- Not independent. Whoever built the system also wrote the tests.
- Not a penetration test. A reachable target is a consequence of permissions on paper; no attack was tried.
- Not proof for real companies. All data is made up.
