# Is Phase 1 finished?

**Date:** 2 January 2027. **Checked by:** the project itself, not an outside party.

**Phase 1** is one connected record of Halden Bank, a fictional bank. (The folder [phase-1](phase-1/README.md) is an older audit of the trust engines.)

**Answer: yes, with one limit.** Every criterion below is met. Line managers are missing and move to Phase 2.

| Criterion, written before building | Result |
|---|---|
| All ten kinds can be stored and connected | 58 records and 98 connections. Every kind and every type of identity occurs |
| The database itself refuses impossible connections | Eight wrong connections refused by SQLite and PostgreSQL |
| No connection between two organisations | Refused |
| Every change keeps who, when, why, before and after | Yes. Editing and deleting the history is refused |
| Two people do not overwrite each other | The second is refused; two transfers at once leave one owner |
| The owner on any past day has one answer | Yes, also after a transfer dated back |
| Missing owners, risks and evidence become questions | Exactly the 14 planted ones are found, and nothing else |
| Accepted evidence and exceptions expire by themselves | Checked on the last day and the day after |
| Halden Freight is unchanged | The research fingerprint and all earlier stored answers are the same |
| 20 wrong passwords at once give at most 5 answers | 5 answered, 15 told to wait. Before: 20 answered |

## How it was checked
- Backend: all tests, on SQLite and PostgreSQL, with the policy server.
- A second calculation with NetworkX agrees with every route, from each of the 58 records and in both directions.
- Website: types, style and tests, on stored real answers.
- The whole system in Docker, used in a real browser: a risk was registered, connected, given an owner and changed. Accessibility rules and a
  phone-sized window were checked too.

## Mistakes found on the way
- Ending a connection gave an empty answer, which the form could not tell from a refusal. The API now returns the record.
- While somebody added records, a reader could see a connection without its record. The order of reading was changed, and a test reads and writes at once.
- The website did not build in Docker because of a type mistake in a test. The type check on its own finds it too.

## What this does not show
- The planted questions and the rules were written by the same author. Blind tests come in Phase 12.
- Nothing was tried with many users, large registers or real data.
- Every analyst may change every record. Finer rights come in Phase 2.
