# Frontend usability audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** Change Lab, Evidence Room, Snapshot Comparison, assistant, Research Lab. **Method:** `frontend/e2e/walkthrough.mjs` in Microsoft Edge
on the running system ([log](evidence/frontend-walkthrough.txt)), then looking at the pictures. 89 automatic tests check the parts.

| Step | Result | Picture |
|---|---|---|
| Assess several projects together, leave one out, ask again | pass | [together](screenshots/21-projects-together.png) |
| Open a project that is not ready | pass | [project](screenshots/22-project-gates.png) |
| A recorded finding names services and data | pass | [impact](screenshots/23-business-impact.png) |
| Weigh the possible fixes | pass | [trade-offs](screenshots/24-trade-offs.png) |
| Run an experiment, read it, download the report | pass | [experiment](screenshots/25-own-experiment.png) |
| These screens on a phone-sized window, and WCAG 2 A and AA by axe-core | pass | |
| All steps of Phase 1 and 2 | pass | |

## What the automatic checks missed
All steps had passed, and the pictures still showed flaws in the new parts. They were corrected before this report:
- With one company, the tables printed an interval such as "26.7 to 26.7". It looked very certain and meant nothing.
- "Depends on what it could change" was hard to understand. It now says "Would feel the effects".

## Limitations
- No other person has tried it.
- Automatic accessibility checks find only a part of all problems. No screen reader was tried.
- Only Microsoft Edge was used.
