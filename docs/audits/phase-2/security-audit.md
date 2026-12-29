# Security audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** the new inputs and answers. The rest was checked in [Phase 1](../phase-1/security-audit.md), and those tests ran again.
**Method:** automated misuse, random log lines, reading. **This was not a penetration test.**

| Topic | Tried | Result |
|---|---|---|
| Access | Rehearse or search as a viewer, or without a login | Refused (403, 401) |
| Impossible assumptions | A credential of somebody else, unknown rules, extra fields | Refused (422), never answered with "nothing to worry about" |
| Rehearsals made to look harmless | Switch rules off, then record the result | The answer names what was left out, the audit log keeps it, and the server records only full rehearsals |
| Secrets | Read the new list of credentials | Names, dates and places only. The system does not store any secret of the company |
| Hostile log lines | Names that contain the engine's own signs and words | **Stopped the rehearsal, or faked a takeover: P2-009, fixed** |
| Refused logins | Used as proof that an old credential is still in use | Counted before: P2-002, fixed |
| Anything that changes a real system | Read all new code | None. Every fix is applied to a copy in memory |

## Limits
- False but well-formed log lines are believed.
- There is still no HTTPS and no limit on requests per person (P1-025).
