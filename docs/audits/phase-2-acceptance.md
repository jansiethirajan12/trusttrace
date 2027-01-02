# Is Phase 2 finished?

**Date:** 2 January 2027. **Checked by:** the project itself, not an outside party.

**Phase 2** is access governance for Halden Bank, a fictional bank. (The folder [phase-2](phase-2/README.md) is an older audit of rehearsal and containment.)

**Answer: yes, with one new gap.** Every criterion below is met. Building it showed that changing an owner now also changes who decides, and any
analyst may do that. It is recorded as G-IAM-05.

| Criterion, written before building | Result |
|---|---|
| The mover example shows all eleven points | Yes, see below |
| A leaver keeps nothing, a joiner gets nothing without approval | Yes, including what was passed on to an agent |
| Nobody approves their own request | Refused by Python, and by SQLite and PostgreSQL themselves |
| Temporary access ends by itself | It works on its last day and not on the day after |
| A refused review ends access | At the same moment |
| Emergency access without a later judgement is found | Yes, once more than three days have passed |
| A conflict that exists only through delegation is found, with both routes | Yes: two people each gave an agent one half of a payment |
| Harmless pairs are not reported | Yes |
| A token is worthless after logging out | 401 |
| A foreign organisation looks like one that does not exist | The same answer to every governance request |
| Halden Freight is unchanged | The research fingerprint and all earlier stored answers are the same |

## The eleven points, for Priya Nair's move from Payments to Technology Operations

| Point | Where the plan shows it |
|---|---|
| Existing access | Every line of "Ends at once" and "Can stay" |
| Needs of the new role | "New", with what it allows |
| Access to remove | "Ends at once": Payment operations, Release a payment |
| Access that can remain | "Can stay". Priya has none; a test gives her one |
| New access that needs approval | Platform operations, decided by Henrik Solberg |
| Far-reaching permissions | Marked on each line, and listed as "may be asked for later" |
| Possible conflicts | With the old access and after the change |
| Affected applications | On each line |
| Access owners | On each line |
| Evidence of approval | Who approved, or "No approval on record" |
| Outstanding reviews | Until when the last confirmation counts, or since when it is overdue |

## How it was checked
- Backend: 1,489 tests passed and 2 skipped (they apply to one of the two databases only), on SQLite and PostgreSQL, with the policy server.
- Exactly the planted gaps are found, and nothing else. Every rule is shown to fire at least once.
- Website: 112 tests, on stored real answers.
- The whole system in Docker, used in a real browser: a request refused for oneself and approved by two others, and the complete move, after which the
  agent had lost its half too. Accessibility rules and a phone-sized window were checked as well.

## Mistakes found on the way
- In SQLite, a refused joiner left half a record behind. Phase 1 had the same weakness. Corrected where the database is opened, with a test that fails
  without the correction. PostgreSQL was not affected.
- What somebody had passed on would have come back with their next access. It now ends for good.

## What this does not show
- The planted gaps and the rules were written by the same author. Blind tests come in Phase 12.
- In the fictional bank one login can play everybody. That shows the process, and does not protect anything.
- Dates of last use are part of the story, not taken from logs.
- Nothing was tried with many users or real data.
