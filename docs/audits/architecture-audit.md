# Architecture audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md).

**Stack:** Python 3.12, FastAPI, SQLAlchemy and Alembic, PostgreSQL 17, NetworkX, Open Policy Agent; Next.js, React, TypeScript, Tailwind, React Flow;
Docker Compose; GitHub Actions. It matches what the brief suggests, so no technology is replaced.

| Checked | Result |
|---|---|
| Separation | The website calculates nothing; the API only calls engines; engines know neither database nor web |
| Integrity | Foreign keys per snapshot, database triggers against edits, a hash per snapshot |
| Consistency | The list of requests is written from the code and tested |
| Errors and logs | One reference per error, no inner details to visitors |
| Scale | Made for one computer. One API process, results kept in memory |
| Extensibility | **Weak for governance:** everything is one frozen company |

<!-- gaps G-ARC -->
### G-ARC-01: No shared record of the organisation

**Critical**, architecture, planned for Phase 1, status: **fixed**

- **Today:** `domain.py` knows identities, systems and permissions. Risk, control, control evidence, issue, exception and third-party assessment do not exist as types or tables.
- **Expected:** One model in which identities, applications, projects, risks, controls, evidence, issues, exceptions, business services and third parties are records that refer to each other.
- **Why it matters:** Every later module needs these relationships. Built separately, they would be ten unconnected lists.
- **Consequence:** No question that crosses two areas can be answered, such as: which business service depends on a control nobody tested?
- **Fix:** Add a governance model beside the existing trust engines.
- **How:** New package `governance`, one table per kind of record, one table of typed connections checked by the database.
- **Depends on:** none
- **Accepted when:** All ten kinds can be stored and connected. A connection of the wrong kind, or to a missing record, is refused by the database itself.
- **Test:** Store and load the whole bank; try wrong, missing and foreign connections directly in the database.
- **Shown by:** `tests/test_governance_records.py`: the whole bank is stored and read back; eight impossible connections, every value list and five contradictions are refused by SQLite and PostgreSQL themselves.

### G-ARC-02: Everything assumes exactly one company

**High**, architecture, planned for Phase 1, status: **fixed**

- **Today:** `latest_snapshot()` picks the newest state of whatever is stored. The website's menu names Halden Freight in its code.
- **Expected:** Records belong to a named organisation, and a request says which one it means.
- **Why it matters:** A bank scenario stored the same way would silently replace the company the research was done on.
- **Consequence:** Mixed-up data, and research results that can no longer be repeated.
- **Fix:** Give governance records an organisation as part of their key.
- **How:** Key (organisation, id) everywhere; connections carry the organisation, so they cannot cross.
- **Depends on:** G-ARC-01
- **Accepted when:** Halden Freight's results are unchanged to the last digit, and no record of one organisation can refer to another.
- **Test:** Research fingerprint and stored samples unchanged; a cross-organisation connection fails.
- **Shown by:** `tests/test_governance_records.py`: connections between two organisations fail. `tests/test_research_results.py` and `tests/test_workbench_samples.py`: Halden Freight's results are unchanged. The older screens still know one company only.

### G-ARC-03: Stored records cannot be changed, only replaced as a whole

**High**, architecture, planned for Phase 1, status: **fixed**

- **Today:** A company is one immutable snapshot. That suits evidence, but no single record can be updated, for example a new owner.
- **Expected:** Governance records change one at a time, and every change keeps who, when, why, before and after.
- **Why it matters:** Governance is a process. Without changes there is no workflow.
- **Consequence:** No remediation, review or approval could ever be recorded.
- **Fix:** Changeable records with an append-only history.
- **How:** A version number per record and a `governance_history` table protected by a trigger.
- **Depends on:** G-ARC-01
- **Accepted when:** Each change adds one history entry that nobody can edit; two people who edit the same version do not overwrite each other.
- **Test:** Change, stale change, and a direct edit of the history in both databases.
- **Shown by:** `tests/test_governance_records.py`: before and after are kept, an old version is refused, and the database refuses to edit or delete history.

### G-ARC-04: All work is done inside the request

**Low**, architecture, planned for Phase 7, status: **open**

- **Today:** Apart from experiments there are no background jobs. Nothing happens unless somebody opens a page.
- **Expected:** Dates such as the end of an exception are noticed without a visitor.
- **Why it matters:** Escalation depends on time passing.
- **Consequence:** An expired exception is seen only when somebody looks.
- **Fix:** Evaluate dates when reading, and offer one command that records escalations.
- **How:** A `manage` command that a scheduler can start; no queue needed at this size.
- **Depends on:** G-ARC-03
- **Accepted when:** Running the command twice records an escalation once.
- **Test:** Move the organisation's date past an expiry and run it twice.
<!-- end -->
