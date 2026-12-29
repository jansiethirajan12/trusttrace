# Findings register, Phase 3

**Date:** 29 December 2026. **Severity:** High = wrong security conclusion, or the system stops; Medium = misleading or incomplete
result; Low = small effect. No finding was rated Critical.

All tests are in `backend/tests/audit/test_change_and_proof.py`; the one with the number of the finding is the smallest example.

## Fixed

| Id | Severity | Component | Defect and impact | Fix | Retest |
|---|---|---|---|---|---|
| P3-001 | High | `assistant/check.py` | A language model could report an incident that never happened, if it wrote it as a suggestion, inside a guess, or beside a harmless sentence. The brief forbids exactly this | Every part of every sentence is checked by itself, whatever its kind | passed |
| P3-002 | Medium | `assistant/check.py` | Numbers written as words above twelve, "half", weekdays and "last week" were not compared with the facts; "not safe" could become "safe" | They are compared, and more statements are checked for being turned around | passed |
| P3-003 | Medium | `assistant/check.py` | Invisible characters, or foreign letters that look like Latin ones, hid a name or a word from every check | Such characters are refused unless the cited fact contains them | passed |
| P3-004 | Medium | `ledger/package.py` | Somebody could delete a record from an exported package and list it as "not found"; the offline check still said that all was well | A record whose hash is in the finding existed, so its absence is reported | passed |
| P3-005 | Medium | `ledger/package.py` | An invented record could be added to a package without notice | Records that the finding does not cite, and duplicates, are refused | passed |
| P3-006 | Medium | `engine/change.py`, `gates.py` | A plan that took one sensitive target away and opened another of the same weight passed the gate, and showed "0 added" | What is gained and what is lost are counted apart | passed |
| P3-007 | Medium | `engine/snapshots.py` | If an approval disappeared while the permission stayed, the Snapshot Comparison did not name the permission. Alone, it could look as if nothing had happened | Permissions that lost or got an approval are listed | passed |

Proof that the tests failed first: [run on the code before Phase 3](evidence/regressions-before-fixes.txt). One example of P3-002, "twenty-five"
instead of 24, was already stopped by the old code.

## Open

| Id | Severity | What | Why it does not block Phase 3 | What to do |
|---|---|---|---|---|
| P3-008 | Medium | The checker does not understand meaning. A wrong conclusion from right words passes | The screen shows the facts below each sentence; with the built-in writer no sentence is invented | Measure it with real models and people who judge the answers |
| P3-009 | Low | Who exported a package, when, and what it says about the rest of the ledger can be edited without notice | The package says so | Sign packages |
| P3-010 | Low | Only stored projects can be assessed together, not a plan typed in | The screen offers only what works | Store typed plans as drafts |
| P3-011 | Low | If several combinations of projects lead to the same problem, they are not listed | The screen says that leaving out one is not enough | Search for the smallest combinations |
| P3-012 | Low | If the API stops during an experiment, the result is lost; the audit log then shows a start without an end | Nothing false is stored, and it takes seconds to repeat | Store the state of a running experiment |
| P3-013 | Low | One person can keep the only place for experiments occupied, for up to ten minutes at a time | For one computer and few users | A queue, or a limit per person |
| P3-014 | Informational | The seven projects, their answer key and the gates were written by the same hand | Stated in lesson 7 | Try plans that somebody else wrote |
