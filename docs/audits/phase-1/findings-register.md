# Findings register, Phase 1

**Date:** 29 December 2026. **Scope:** defects confirmed during the Phase 1 audit. **Method:** every defect got a test before its fix;
the test had to fail first. **Severity:** High = wrong security conclusion, or the system stops; Medium = misleading or incomplete
result, or a crash that a user can cause; Low = small effect. No finding was rated Critical.

Tests: `R` = `backend/tests/audit/test_regressions.py`, `S` = `test_security.py` in the same folder, `W` = `frontend/src/tests/session.test.ts`.
How to reproduce: the test with the number of the finding is the smallest example. Proof that the tests failed first:
[regressions](evidence/regressions-before-fixes.txt), [security](evidence/security-before-fixes.txt).

## Fixed

| Id | Severity | Component | Defect and impact | Fix | Test | Retest |
|---|---|---|---|---|---|---|
| P1-001 | High | `engine/discovery.py` | A permission that had ended came back, because its earlier, legitimate use looked like unexplained use | Each use is compared with what was held on that day | R `p1_001` (2) | passed |
| P1-002 | High | `engine/authority.py`, `discovery.py` | A child agent kept what its parent had lost, or its parent was said never to have had it | Handed-on authority is compared with what the parent held at that moment and holds now | R `p1_002` | passed |
| P1-003 | Medium | `engine/discovery.py` | A refused token request counted as a delegation | Only successful requests count | R `p1_003` | passed |
| P1-004 | High | `engine/discovery.py`, `authority.py` | One log line with an unknown application, action or name stopped the whole analysis. An attacker could blind the system | Unknown items are added, marked as unregistered and rated cautiously | R `p1_004` | passed |
| P1-005 | Medium | `engine/discovery.py`, `debt.py` | A company without logs, or with a single moment, crashed the analysis | Both cases are handled | R `p1_005` | passed |
| P1-006 | Medium | `engine/discovery.py` | An identity that received a token but had not acted yet was not discovered | The receiver of a token is added | R `p1_006` | passed |
| P1-007 | Medium | `engine/authority.py` | The route shown for a permission depended on the order of the records | All routes grow step by step, so the shortest always wins | R `p1_007` and a property test | passed |
| P1-008 | Medium | `engine/authority.py` | A person's own permission was shown as "nobody is accountable" | A person is the origin of their own permission | R `p1_008` | passed |
| P1-009 | Medium | `engine/authority.py` | The lineage named the credential on record, not the one really used | Credentials come from the log lines of that use | R `p1_009` | passed |
| P1-010 | High | `domain.py`, `engine/authority.py` | An identity could approve its own power, and it then counted as approved | Self-approval never counts, and is reported | R `p1_010` | passed |
| P1-011 | Medium | `engine/graph.py`, `engine/records.py` | Two kinds of connection had no evidence that could be opened | Every connection names records, and each of them opens | R `p1_011` and an integrity test | passed |
| P1-012 | High | `engine/authority.py` | 16 agents that delegate to each other froze the search for loops until the program died | One loop per connected group | R `p1_012`, with a time limit | passed |
| P1-013 | Medium | `research/datasets.py` | An earlier state already knew later owners and end dates | Later changes are undone | R `p1_013` | passed |
| P1-014 | Medium | `engine/discovery.py`, `authority.py` | An agent that renewed its own token was shown as delegating to itself | Self-delegation gives nothing. Found by property testing | R `p1_014` | passed |
| P1-015 | Medium | `engine/authority.py` | A second route to a permission was missed in some circles, so removing one route looked sufficient | Asks who still has it if this identity does not. Found by property testing | R `p1_015` | passed |
| P1-016 | Low | `engine/graph.py` | A planned connection with several permissions was listed twice | Listed once with all permissions. Found by the integrity audit | R `p1_016` | passed |
| P1-017 | Medium | `api/limits.py`, `api/people.py` | On PostgreSQL, a name with the character number 0 caused an internal error, even without a login | Refused with 400 or 422 | S `p1_017` | passed |
| P1-018 | Low | `api/people.py` | A huge number in `/audit?before=` caused an internal error (administrators only) | Refused with 422 | S `p1_018` | passed |
| P1-019 | Medium | `api/limits.py` | No limit on the size of a request, even without a login | More than 1 MB is refused with 413, also if the size is not announced | S `p1_019` | passed |
| P1-020 | Low | `frontend/src/app/api/[...path]/route.ts` | An address that cannot be decoded crashed the website's request | Refused with 400 | W `P1-020` | passed |
| P1-021 | High | `db/companies.py`, `ledger/package.py` | Stored source records could be changed without anybody noticing, although findings rest on them | Triggers, a hash per stored company that is checked before use, and a hash of each cited record in the ledger | `test_integrity.py` | passed |
| P1-022 | Medium | `engine/detections.py` | Circular trust was calculated but never shown to a user | It is one of the 19 rules, visible in Investigations | `test_functional.py` D-06 | passed |
| P1-023 | Low | `frontend/src/components/universe/universe.tsx` | The drift alert line of 30 was written into the website, so changing the setting would have made the two disagree | The API delivers it | `universe.test.tsx`; found by reading | passed |
| P1-031 | Medium | `frontend/src/lib/map.ts`, `components/universe/map.tsx` | A connection that points backwards ran straight through both names, as if they were crossed out, on the most important agent of all. Found by looking at the screenshots; no automatic check had noticed | A line leaves on the side where the other item is | `map.test.ts` `P1-031` | passed, [screenshot](screenshots/02-inspect-a-node.png) |
| P1-032 | Low | `components/universe/map.tsx` | The map touched the left and right edges, so arrows there were cut off. Found by looking | A margin of 4% | `e2e/walkthrough.mjs` measures the margin | passed |
| P1-033 | Medium | `engine/authority.py` | If two delegations began at the same moment and the first giver never had the permission, everybody further down the chain was accused too, depending on the ids. The calculated power was right; the blame was not. Found by property testing in the last full run, after several runs had not found it | Of the delegations from one moment, only the source is marked | R `p1_033` (3), and property tests with 1,500 instead of 150 examples | passed, [before the fix](evidence/p1-033-before-fix.txt) |

P1-020 to P1-023 were found by reading the code. P1-021 to P1-023 were missing abilities rather than wrong results, so their tests were
written together with the fix. Their "failed first" is not on record.

## Open

| Id | Severity | What | Why it does not block Phase 1 | What to do |
|---|---|---|---|---|
| P1-024 | Medium | Precision falls to 80% when 15% of events and 5% of approvals are missing: a missing approval looks like an unapproved permission | It is a property of the method, not a wrong calculation, and every such detection says "wrong if an approval is missing" | Measure how complete the approval data is, and lower the confidence accordingly |
| P1-025 | Medium | No HTTPS, and no limit on the number of requests per person | All ports are reachable from this computer only | Needed before anyone else can reach it |
| P1-026 | Low | CVE-2026-137940 in `pillow` 13.0.0, which `reportlab` needs; no corrected version existed on 29 December 2026 | TrustTrace puts no images into its PDFs and never opens an image | Update when a corrected version appears |
| P1-027 | Low | Discovery takes about four times as long when the company doubles (2.2 s for 1,184 items) | The demo company takes 0.04 s | Compare only machines that were active in the same hours |
| P1-028 | Low | The first owner of an item is known only if the change of owner was logged | The registry keeps no history of its own | Store ownership with dates |
| P1-029 | Informational | `/docs` and `/openapi.json` can be read without a login | They describe the interface and contain no data of the company | Switch off before a real deployment |
| P1-030 | Informational | Eleven functions have many branches; the longest are `check_change` and the generator's `company` | They are lists of simple checks, and covered by tests | Split when they change next |
