# Data integrity and evidence audit

**Date:** 29 December 2026. **Auditor:** the project itself, not an outside party.

**Scope:** source records, connections, detections, ledger, exported packages. **Method:** `backend/tests/audit/test_integrity.py` on
SQLite and PostgreSQL, and one deliberate change in the running system.

## The deliberate change
One log line was altered directly in PostgreSQL, so that it named another person ([raw output](evidence/deployment.txt)).

| Step | Expected | Actual |
|---|---|---|
| Ordinary `UPDATE` | The database refuses | `this table is append-only` |
| Protection switched off first, then `UPDATE` | The change succeeds, but is noticed | `ALTERED: the records do not match the hash made when they were stored` |
| Ask the API afterwards | No answer that rests on altered data | 503, `Nothing is calculated from it` |

Before this audit, the second step would have gone unnoticed (P1-021).

## Other results

| Check | Result |
|---|---|
| Every connection names a record, a class (confirmed, inferred, hypothetical) and sensible dates | passed |
| Every reference in the records leads somewhere; missing owners stay missing | passed |
| Every detection cites records that are about its subject | passed |
| A changed finding breaks the ledger | detected, at the right entry |
| A changed finding or a removed record in an exported file | detected without a database |
| Storing another state does not change an older one | passed |
| A record AND the hash of its company are changed | still exposed by a finding recorded earlier |
| The same company gives the same hash on another database | passed |

## What a hash chain cannot do
A hash makes changes visible. It does not prevent them. A test proves the limit on purpose: whoever can rewrite the whole ledger and
calculate all hashes again produces a chain that looks intact. Only a copy of the latest hash, **kept somewhere else**, exposes that.
It is tamper-evident, not tamper-proof. It also cannot tell whether a record was true when it was stored.

## Limitations
- States that were stored before this version have no hash. They say so instead of claiming to be intact.
- The hashes are not signed and not stored with an outside party.
