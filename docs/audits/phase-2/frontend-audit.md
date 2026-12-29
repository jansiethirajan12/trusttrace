# Frontend usability audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** Breach Rehearsal, Trust Drift, and the new Trust Debt. **Method:** `frontend/e2e/walkthrough.mjs` in Microsoft Edge on the
running system ([log](evidence/frontend-walkthrough.txt)), then looking at the pictures. 79 automatic tests check the parts.

| Step | Result | Picture |
|---|---|---|
| A solved problem stays in the history of drift | pass | [drift](screenshots/14-drift-solved.png) |
| Debt: history, projection, what to solve first, what was solved | pass | [debt](screenshots/15-trust-debt.png), [solved](screenshots/16-trust-debt-solved.png) |
| Rehearse, compare routes, see where every route must pass | pass | [reach](screenshots/17-rehearsal.png), [points](screenshots/18-points-to-close.png) |
| Find and compare fixes | pass | [containment](screenshots/19-containment.png) |
| Only a stolen credential; switch a rule off | pass | [assumptions](screenshots/20-stolen-credential.png) |
| The three screens on a phone-sized window, and WCAG 2 A and AA by axe-core | pass | |

## What the automatic checks missed
All steps had passed, and the pictures still showed three flaws in the new parts. All were corrected before this report:
- The drift screen said "crossed the alert line" but not that the score is low again, and marked a past action as still open.
- On the debt chart, the names of the months stood at uneven distances.
- The list of identities ended after 20 without saying so.

## Limitations
- No other person has tried it.
- Automatic accessibility checks find only a part of all problems. No screen reader was tried.
- Only Microsoft Edge was used.
