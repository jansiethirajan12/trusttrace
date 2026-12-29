# Security audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** the new inputs, answers and the second process. The rest was checked in [Phase 1](../phase-1/security-audit.md) and
[Phase 2](../phase-2/security-audit.md), and those tests ran again. **Method:** automated misuse and reading. **This was not a penetration test.**

| Topic | Tried | Result |
|---|---|---|
| Access | Start an experiment or a joint assessment as a viewer, or without a login | Refused (403, 401) |
| Experiments used to run something else | Extra fields, text instead of numbers, values outside the limits | Refused (422). Only checked numbers reach the command, and no shell is involved |
| Experiments used to overload the computer | Start a second one | Refused (409). At most five companies, and an end after ten minutes |
| Secrets in the second process | Look at what it is given | No password and no database address. It cannot write to the database |
| Right answers leaking into the engines | Load all engines and the assistant in a fresh process | They never load the generator or its answers; a test checks this. The API does load the generator, because an administrator may store a new fictional company, and drops the answers at once |
| Unwanted results | Change or delete a finished experiment | Refused by the database |
| Invented incidents in an answer | Suggestions, guesses, half sentences, look-alike letters | **Got through before: P3-001 to P3-003, fixed** |
| Forged packages | 150 random changes, a removed record, an added one | **The last two were not noticed before: P3-004 and P3-005, fixed** |
| Error messages | Let an experiment fail | The screen says that it failed; the reason is only in the log |

## Limits
- Whoever can edit a package and has no fear of a comparison with the ledger can still change who exported it and when (P3-009).
- There is still no HTTPS and no limit on requests per person (P1-025).
