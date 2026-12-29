# Functional audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** everything the project brief asks of these parts. **Method:** compare with the brief, then test through the API, with hand-made
companies, and [in a browser](frontend-audit.md).

| The brief asks for | Before Phase 3 | Now | Test |
|---|---|---|---|
| Compare the present and the planned company | Present; hid an exchange of targets (P3-006) | Gained and lost are shown apart | `p3_006` |
| Security gates that name what is missing | Present | Same; each gate is also tested for judging only what concerns it | "judges only what concerns it" |
| A safer version of a plan | Present | Same | `test_safer.py` |
| Effects of several planned changes at once | Missing: each project was judged alone | Up to ten together, with what only the combination causes, the route, and the projects it takes | `test_together.py` |
| A finding with its business impact | Services and data were only a list of names | Services with criticality, data with its class, and what depends on them, in the ledger, on the screen and in the PDF | "mean for the business" |
| Exported evidence that can be checked | Present; missing and added records went unnoticed (P3-004, P3-005) | Noticed | `p3_004`, `p3_005` |
| Compare two stored states | Lost approvals were not named (P3-007) | Named | `p3_007` |
| The assistant explains, compares, weighs options and never invents | No trade-offs; inventions possible (P3-001) | Weighs the fixes; the checker is stricter | `p3_001` to `p3_003` |
| Controlled experiments in the Research Lab, with a report | Only stored results | Choose companies and missing records, measure, compare, download, repeat | `test_experiments.py` |

## All tests, on the final code

| What | Result |
|---|---|
| Backend, with SQLite, PostgreSQL 17 and the policy server | 1,115 passed |
| Website | 89 passed |
| Browser walkthrough of the running system | 24 of 24 steps passed |

## Breaking the code on purpose
Two samples of 100 changes each:

| Run | Noticed |
|---|---|
| [First](evidence/mutation-first-run.txt) | 65 |
| [Second](evidence/mutation-second-run.txt), after new tests | 82 |

They cannot be compared directly: the samples differ, and the first also broke the settings of experiments without running their tests. The
second leaves that file out, because measuring real experiments a hundred times takes too long. The first run did show real gaps: nobody
would have noticed a security gate that judges plans it has nothing to do with.
