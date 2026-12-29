# Findings register, Phase 2

**Date:** 29 December 2026. **Severity:** High = wrong security conclusion, or the system stops; Medium = misleading or incomplete
result; Low = small effect. No finding was rated Critical.

All tests are in `backend/tests/audit/test_response.py`; the one with the number of the finding is the smallest example.

## Fixed

| Id | Severity | Component | Defect and impact | Fix | Retest |
|---|---|---|---|---|---|
| P2-001 | Medium | `engine/drift.py`, `history.py`, `debt.py` | Solving a problem erased it from the past: drift and debt of earlier months fell to zero as well | Begin and end of every unapproved permission are worked out from the days on which power changed | passed |
| P2-002 | Medium | `engine/drift.py` | A refused login counted as proof that an expired credential or a retired account was still in use | Only accepted actions count | passed |
| P2-003 | Medium | `engine/attack.py`, `research/oracle.py` | A stored secret that had expired was always a way in | Only if the logs show that it was accepted after its end | passed |
| P2-004 | Medium | `engine/remediation.py`, `api/lab.py` | The case "only a credential was stolen" could not be chosen in the API, so replacing one always looked useless. In the engine, replacing *any* credential counted as the solution | The stolen credential is named, and only replacing that one helps | passed |
| P2-005 | Medium | `engine/remediation.py` | Replacing a credential was called harmless although another agent worked with it every week | Regular use by others is reported as work that stops | passed |
| P2-006 | Low | `engine/remediation.py` | Routes before a fix included those behind an approval, routes after it did not, so the effect looked larger | Both are counted alike | passed |
| P2-007 | Medium | `engine/attack.py` | Beyond 2,000 routes, targets, the shortest route and useful fixes could be missing | Fixes are found without the list; every target keeps its shortest route | passed |
| P2-008 | Medium | `engine/remediation.py` | If two routes had to be closed together, the search found nothing harmless and recommended to stop real work | It starts with all harmless fixes and drops those that are not needed | passed |
| P2-009 | High | `engine/attack.py`, `change.py` | One log line with a vertical bar in a name stopped the rehearsal, and one with the action "disrupted" or "control" could look like a takeover. An attacker could use both. Found only in the last deep run of random log lines | Only the last bar separates, signs in names are encoded, and the two words are reserved | passed |

Proof that the tests failed first: [P2-001 to P2-007](evidence/regressions-before-fixes.txt), run on the code before Phase 2.
[P2-008](evidence/p2-008-before-fix.txt) and [P2-009](evidence/p2-009-before-fix.txt) ran on today's code with only that fix taken out.
P2-004 was partly a missing ability, so some of its tests fail on the old code simply because it did not exist.

## Open

| Id | Severity | What | Why it does not block Phase 2 | What to do |
|---|---|---|---|---|
| P2-010 | Medium | Work that is neither documented nor in the last 180 days of logs, such as a yearly closing, is not protected by "breaks nothing" | The screen says "documented or visible in the logs" | Let owners confirm a fix before it is carried out |
| P2-011 | Low | "Let a permission expire" has no date; the figures show the state afterwards | A note says so | Ask for a date, and show both states |
| P2-012 | Low | When an identity lost its owner, or was registered late, is unknown, so such debt counts from the beginning and never appears as solved | The registry keeps no history (P1-028) | Store ownership and registration with dates |
| P2-013 | Low | Routes of more than 14 steps are not listed | What can be reached is exact all the same, and the screen states the limit | None needed for now |
| P2-014 | Informational | The weights of exposure, drift and debt are our own choice | Every weight is visible in `config.py` | Compare them with real incidents, if there ever are data |
