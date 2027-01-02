# Evidence and data integrity audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md).

| Checked | Result |
|---|---|
| Origin | Each relation is declared, observed, inferred or simulated |
| Integrity | Hash per snapshot, chained ledger, offline check of packages. Tamper-evident, not tamper-proof |
| History | States can be compared; single records have none |
| Duplicates and conflicts | The database refuses duplicate ids; conflicting sources are not modelled |
| Confidence | Stated per detection with its reason; separate from severity |

<!-- gaps G-EVI -->
### G-EVI-01: Evidence means log lines only

**High**, evidence and data, planned for Phase 1, status: **fixed**

- **Today:** Findings cite log lines and registry entries, well protected by hashes. Documents that prove a control, with period, owner and state, do not exist.
- **Expected:** Evidence records with a period, state, owner and what they support.
- **Why it matters:** Assurance rests on documents about a period, not on single events.
- **Consequence:** No statement about a control could be supported.
- **Fix:** Evidence records.
- **How:** Record with state and period in Phase 1; requests, review and upload in Phase 4.
- **Depends on:** G-ARC-01
- **Accepted when:** Seven states exist, and accepted evidence can still be too old.
- **Test:** Evidence of each state; evidence whose period ended too long ago.
- **Shown by:** `tests/test_governance_bank.py`: each of the seven states leads to its own next step, and accepted evidence becomes too old by itself. Moving evidence through its states is a process of Phase 4.

### G-EVI-02: Ownership has no history

**High**, evidence and data, planned for Phase 1, status: **fixed**

- **Today:** `owner` is one field. Only an event `owner.changed` shows that it was ever different.
- **Expected:** Owner with role, start, end, reason and approval. Never two at the same time for one role.
- **Why it matters:** The question is often: who was responsible then?
- **Consequence:** Responsibility can be disputed afterwards.
- **Fix:** Ownership periods.
- **How:** One row per period; the database allows only one open period per record and role.
- **Depends on:** G-ARC-01
- **Accepted when:** The owner on any past day has one answer.
- **Test:** Transfer, backdated transfer, two at once.
- **Shown by:** `tests/test_governance_records.py`: the owner on five days, a transfer dated back, and two transfers at once.

### G-EVI-03: Exported packages are not signed

**Medium**, evidence and data, planned for Phase 11, status: **open**

- **Today:** A package holds hashes and can be checked offline. Whoever can edit it can also recalculate the hashes around the finding (open since P3-009).
- **Expected:** A signature from a standard method, with documented handling of the key.
- **Why it matters:** A hash shows that something changed, not who made it.
- **Consequence:** The receiver must trust the way the file arrived.
- **Fix:** Sign packages.
- **How:** Ed25519 from an established library; the key comes from the environment.
- **Depends on:** none
- **Accepted when:** A changed or re-hashed package fails the check.
- **Test:** Change one character, recalculate the hashes, verify.

### G-EVI-04: No data from outside

**Medium**, evidence and data, planned for Phase 11, status: **open**

- **Today:** Companies come only from the built-in generator. There is no import.
- **Expected:** CSV and JSON import with preview, checks and rollback; AWS policy and CloudTrail-style files.
- **Why it matters:** Anybody can find problems they planted themselves.
- **Consequence:** The evaluation stays 'on our own data'.
- **Fix:** Import with checks.
- **How:** Read, check and preview without storing; then store all or nothing.
- **Depends on:** G-ARC-01
- **Accepted when:** A faulty file changes nothing and lists every fault with its line.
- **Test:** Duplicates, missing owners, unknown references, hostile content.

### G-EVI-05: Missing approval records look like missing approvals

**Medium**, evidence and data, planned for Phase 11, status: **open**

- **Today:** With 5% of approval records lost, precision falls to about 80% (Phase 3 measurement, open since then).
- **Expected:** Explicit, inferred, missing, conflicting, expired and unverified are different states, and confidence falls with them.
- **Why it matters:** Real approval records have holes.
- **Consequence:** False accusations.
- **Fix:** Approval states and separate data quality.
- **How:** Estimate the completeness of the source first, then lower the confidence.
- **Depends on:** G-ARC-01
- **Accepted when:** Measured again on unseen companies, with the result stated whatever it is.
- **Test:** The Research Lab with lost approvals.
<!-- end -->
