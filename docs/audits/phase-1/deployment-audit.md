# Integration and deployment audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** both routes of the README, configuration, failure, restart, logs. **Method:** a clean copy of the project in an empty folder,
following only the README. Raw: [output](evidence/deployment.txt).

| Check | Result |
|---|---|
| Install, then `demo`, `watch`, `changes` | pass |
| `init-env` creates the configuration with random secrets | pass; Git ignores the file |
| `docker compose up -d --build --wait` | pass; 52 s with most images already downloaded |
| Order: database, tables and company, API, website | pass; each waits for the one before |
| Create a login, store an earlier state, `check-records` | pass |
| Second route: only the database in Docker, API and website by hand | pass, with Node.js 26 |
| Policy server stopped | an assessment gives 503, everything else works |
| Database stopped, then started | `/health` gives 503, then works again without a restart of the API |
| Complete stop and start | pass, 19 s; data and logins stay |
| Logs | One line per request with route, status and time; no names, passwords or tokens in it |
| Container of the API | not root, files read-only |
| Upgrade of an older database, undo, repeat | pass, automatic tests on SQLite and PostgreSQL |

## Limitations
- Tried on one Windows computer. The first download of the images was not timed.
- There is no HTTPS and no backup. The system is for one computer, not for the internet (P1-025).
- The policy server has no health check of its own; without it, assessments refuse to answer.
