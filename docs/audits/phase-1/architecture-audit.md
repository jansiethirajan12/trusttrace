# Architecture and code quality audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** `backend/trusttrace`, `frontend/src`, database migrations. **Method:** reading the code, `ruff` (also with its rules for
complexity, unused arguments, security and dates), `eslint`, TypeScript checks, and tests that enforce the boundaries.

## Results

| Question | Result | Where |
|---|---|---|
| Are calculations separate from storage and web? | Yes. Engines are functions of an unchangeable `World` | `engine/`, `domain.py` |
| Could an engine peek at the planted answers? | No. A test forbids any mention of them in `engine/` and `api/` | `seeding.py` is the only meeting point |
| Is there one source for each rule? | Now yes: 19 rules in one file, severities and limits in one configuration. Before, the website had its own alert line (P1-023) | `engine/detections.py`, `config.py` |
| Are identity, running copy, credential, mandate and effective permission kept apart? | Yes; the last one is calculated and never stored | [graph model](../../architecture/graph-model.md) |
| Do the migrations build what the code expects? | Yes, tested, including undo and the upgrade of older data | `db/migrations`, `test_companies_in_database.py`, `test_projects.py` |
| Is API input checked? | Yes: types, limits, length, total size | `api/limits.py`, `api/people.py` |
| Does the API document match the code? | Yes, a test compares them | [api.md](../../architecture/api.md) |
| Decorative buttons or invented answers? | None found by reading the three core screens; their main functions were used against the running system | [frontend audit](frontend-audit.md) |
| Lint and types | `ruff`: clean. TypeScript: clean. `eslint`: no errors, one warning about style in `postcss.config.mjs` | |

## Found
P1-011, P1-013, P1-016, P1-022, P1-023 (fixed), P1-027, P1-028, P1-030 (open). See the [register](findings-register.md).

## Limitations
- Reading finds what the reader looks for. The most serious mistakes were found by tests, not by reading.
- The first question after a start reads and analyses the whole company in memory. That suits a few thousand records, not millions.
