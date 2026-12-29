# Phase 3 audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** what the first two audits left out: Security Change Lab, Evidence Room, Snapshot Comparison, research assistant and Research Lab.
The core was the subject of [Phase 1](../phase-1/README.md), the response to a breach of [Phase 2](../phase-2/README.md). **Data:** only the
fictional company Halden Freight.

| Report | Question |
|---|---|
| [Functional](functional-audit.md) | Does it do what it promises? |
| [Research validation](research-validation.md) | How good are its answers, compared with a second calculation? |
| [Security](security-audit.md) | Can it be misused or misled? |
| [Frontend usability](frontend-audit.md) | Can a person work with it? |
| [Findings register](findings-register.md) | What was wrong, and what still is? |
| [Exit report](phase-3-exit-report.md) | Is Phase 3 finished? |

Raw results are in [evidence](evidence), pictures in [screenshots](screenshots).

**In short:** four missing abilities were built. Seven defects were fixed, one of them High. Seven findings are open, one Medium, five Low and
one Informational.

## What this audit is not
- Not independent. Whoever built the system also wrote the tests.
- Not a penetration test.
- Not proof for real companies. All data is made up.
- Not a test of a language model. The checker was tried with sentences written by hand and by simple recipes.
