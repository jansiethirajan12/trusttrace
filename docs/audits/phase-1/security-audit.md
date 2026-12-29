# Security audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** API, login, website, assistant, containers, dependencies. **Method:** automated attacks on a local copy
(`backend/tests/audit/test_security.py`, and the older tests for accounts, API and assistant), scanners (`pip-audit`, `npm audit`,
`bandit`), reading. **This was not a penetration test.**

## OWASP Top 10 (2021)

| Topic | Tried | Result |
|---|---|---|
| Access control | Every address without a login; every role; raising one's own role | Refused. Only `/health` and the login itself are open, plus the API description (P1-029) |
| Cryptography | Forged, unsigned and foreign tokens; secrets in the project | Refused; no secret found. No HTTPS (P1-025) |
| Injection | SQL, script, path and template text in every kind of field; character number 0 | Treated as text. Character 0 crashed a request: P1-017, fixed |
| Insecure design | Policy server or database switched off | No verdict instead of a guess (503), tested on the running system |
| Misconfiguration | Security headers, container user, writable files, open ports | Not root, read-only files, ports only on this computer |
| Vulnerable components | `npm audit`: 0. `pip-audit`: `pillow` (P1-026), and `pip` itself, which is only used to install | One open, Low |
| Login failures | Guessing, disabled accounts, old tokens | After too many failures, 15 minutes of waiting; a disabled login loses its power at once |
| Data integrity | Records and findings changed in the database | Noticed, see [evidence integrity](evidence-integrity-audit.md); before: P1-021 |
| Logging | Errors, actions of administrators | Logged without secrets; the user sees only a reference number |
| Requests to other servers | Can a user make the server call an address? | No field accepts one |

## Risks of AI agents

| Risk | Result |
|---|---|
| Instructions hidden in records ("ignore the rules") | Shown as text. The assistant may only cite facts that the engines calculated; a checker rejects the rest |
| The assistant acts by itself | It has no tools and changes nothing |
| An agent approves its own power | Was possible: P1-010, fixed |
| An agent passes on more than it has | Detected and shown as an expansion |
| An agent acts with another's credential | Detected |
| One strange log line blinds the analysis | Was possible: P1-004, fixed |
| Loops of delegation freeze the analysis | Was possible: P1-012, fixed |

`bandit`: no Medium or High result, eight Low ones, all read: random numbers for made-up data and statistics (5), a word that only
looks like a password (2), and a helper that escapes text for the PDF (1).

## Limitations
- No limit on the number of requests per person (P1-025), and no protection against somebody who already controls the computer.
- How often a real AI model gets a wrong sentence past the checker was not measured.
- [Security tests before the fixes](evidence/security-before-fixes.txt) show what failed.
