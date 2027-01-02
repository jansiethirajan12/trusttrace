# Is Phase 3 finished?

**Date:** 2 January 2027. **Checked by:** the project itself, not an outside party.

**Phase 3** is technology risk for Halden Bank, a fictional bank. (The folder [phase-3](phase-3/README.md) is an older audit of the change lab and
the assistant.)

**Answer: yes, with one limit.** Every criterion below is met. The limit: the app cannot review evidence yet, so a control cannot be shown to work
inside the app. That is
Phase 4, and until then only evidence from the fictional scenario counts.

| Criterion, written before building | Result |
|---|---|
| Inherent and residual risk are separate, and each explains itself | Yes, as sentences that can be followed by hand |
| The same risk with working, failed and untested controls | Three explained answers. Only the working one lowers it |
| A new method changes no old rating, and the page says which are out of date | Yes, with what would come out today |
| Two methods, one risk, two explained results | Yes |
| An accepted risk stays visible with its full rating | Yes, also after the time is over |
| Acceptance by a person without authority is refused | Yes, and nobody can accept a critical risk |
| Nobody confirms their own rating or their own proposal | Refused by Python, and by SQLite and PostgreSQL themselves |
| Finished work alone does not close a risk | Yes. It needs a new rating, confirmed by somebody else |
| Halden Freight is unchanged | The research fingerprint and all earlier stored answers are the same |

## The scenario: an agent with too much access

| Step | Where |
|---|---|
| Too much access is found | Access Governance: create and release a payment in one hand |
| Its effective rights are calculated | With the route of each right, and who passed it on |
| Affected applications and services | "What it would touch" |
| The risk and its owner | Registered from the finding, with the source |
| Rating before controls | High |
| Controls and their state | One is only planned, one has no accepted evidence: neither lowers it |
| Rating after controls | Still high, with the reason |
| What could help | From rules, with the rating it would lead to |
| The decision | Proposed by one person, agreed by another. Agreeing to one's own proposal is refused |
| The work | The right is taken back, in Access Governance |
| The check afterwards | A new rating, confirmed by a second person |
| Closing | By somebody who neither owns the risk nor worked on it |

The whole way runs as a test, and in a real browser.

## How it was checked
- Backend: 1,672 tests passed and 2 skipped (they apply to one of the two databases only), on SQLite and PostgreSQL, with the policy server.
- The calculation was compared with a second, differently written one, for every combination of likelihood, impact and control conclusions.
- Exactly the planted gaps are found, and nothing else.
- Website: 127 tests, on stored real answers.
- The whole system in Docker, used in a real browser. Accessibility rules and a phone-sized window were checked as well.

## Mistakes found on the way
- Anybody could end an agreed plan by proposing another one. Now the old one applies until the new one is agreed.
- In SQLite two people could both decide about the same thing at the same moment, also in access requests from Phase 2. Corrected in one place for
  both.
- A right that had been passed on could not be taken back in the app, so the agent's problem could be seen but not solved. Now it can.
- A list on the risk page was built wrongly for screen readers. The accessibility check found it.

## What this does not show
- The planted gaps and the rules were written by the same author. Blind tests come in Phase 12.
- Whether the example method is a good one. It is made up.
- Whether people judge well. The app only makes them give a reason and ask a second person.
- Nothing was tried with many users or real data.
