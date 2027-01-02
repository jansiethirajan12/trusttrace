# Is Phase 4 finished?

**Date:** 2 January 2027. **Checked by:** the project itself, not an outside party.

**Phase 4** is control assurance for Halden Bank, a fictional bank.

**Answer: yes.** Every criterion below is met, within the [limits](../architecture/control-assurance.md#limits).

| Criterion, written before building | Result |
|---|---|
| A control without an owner, risk or evidence is listed as a question | Yes |
| Design and operation are two conclusions, each with a tester, a period and evidence | Yes, and there is no field that mixes them |
| A control cannot be called effective without an accepted operating test for the period | Yes. The conclusion is calculated, so nobody can enter it |
| Good design and failed operation; good design and no test | Two different answers. Neither may lower a risk |
| Failed, missing, incomplete, insufficiently tested and unverified are different answers | Yes, with one test for each |
| The privileged-access review with incomplete evidence is "not concluded", with the next step | Yes, with the name of the person who has to act |
| Nobody confirms their own test or accepts their own evidence | Refused by Python, and by SQLite and PostgreSQL themselves |
| A deficiency is closed by a later test, not by saying so | Yes. A failed retest sends it back |
| A risk is lowered only by what was tested | Yes. Both screens use the same rule |
| Halden Freight is unchanged | The research fingerprint and all earlier stored answers are the same |

## The scenario: the review of privileged access

| Step | What the app says |
|---|---|
| 14 of 22 accounts were reviewed, about 8 nothing is known | Not concluded: the evidence is incomplete |
| The next step | Jonas Feld has to provide the missing part |
| He hands in a file and tries to accept it himself | Refused |
| Somebody else accepts it, until a day | Still "incomplete", because the test was done with the old evidence |
| A third person tests again, and the test is confirmed | Works as intended, and a risk may be rated lower because of it |

The whole way runs as a test, and in a real browser.

## How it was checked
- Backend: 1,911 tests passed and 2 skipped (they apply to one of the two databases only), on SQLite and PostgreSQL, with the policy server.
- Exactly the planted gaps are found, and nothing else.
- Website: 137 tests, on stored real answers.
- The whole system in Docker, used in a real browser, with a file of 340 kB. Accessibility rules and a phone-sized window were checked as well.
- Each commit with new backend code was tested alone as well: on SQLite, because PostgreSQL had stopped on the test computer by then. The random
  test named below was the only one that failed.

## Mistakes found on the way
- Accepted evidence could still be changed in the register, so its period could have been stretched after the review. Now it is locked as soon as it is
  handed in.
- The day until which evidence counts could be typed in by anybody. Now only a review sets it.
- Technology Risk asked only for accepted evidence. So a control that nobody had tested could lower a risk.
- A test could claim a longer period than its evidence covered. Now the uncovered days are named.
- Several commits of Phase 2 failed the checks on GitHub, because generated files came one commit later than the code they describe. The finished
  phase passed. The commits after that were corrected before they were published.

## Found while testing, and still open
A random test failed on a case from Phase 2: the program that checks the breach rehearsal was wrong, the rehearsal was right. It is rare, and the
stored study is not affected. It is written down as G-EVI-06 in the [gap register](consolidated-gap-analysis.md).

## What this does not show
- The planted gaps and the rules were written by the same author. Blind tests come in Phase 12.
- Whether the sample sizes and the five questions are good ones. They are made up, and constants in the code.
- Whether evidence is true. The app checks dates, numbers, the kind of file and who decided.
- There is no virus scan for uploaded files.
- Nothing was tried with many users or real data.
