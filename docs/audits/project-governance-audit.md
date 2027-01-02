# Project, issue and exception governance audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md).

The Security Change Lab applies a planned project to a copy of the company and judges it by named gates, never by a score. That idea fits go-live
readiness exactly and is kept. Everything around it is missing: how a project starts, what it must deliver, who agrees, and what happens with what is left open.

<!-- gaps G-PRJ G-ISS -->
### G-PRJ-01: Projects are assessed only for access

**High**, project and change, planned for Phase 6, status: **open**

- **Today:** Seven planned projects are checked by security gates. There is no initiation, materiality, third-party assessment, milestone or review after go-live. Projects cannot be created; a plan typed in is not stored.
- **Expected:** The full life of a project, from first screening to the review after go-live.
- **Why it matters:** Project delivery in a bank is mostly these steps.
- **Consequence:** The project part looks like a security tool, because it is one.
- **Fix:** Project records with assessments and approvals.
- **How:** Project and its connections in Phase 1, lifecycle in Phase 6; the Change Lab becomes its access assessment.
- **Depends on:** G-ARC-01, G-RSK-01, G-BMC-01
- **Accepted when:** A project can be created, assessed and stopped by named blockers.
- **Test:** Digital Payments Transformation from start to go-live.

### G-PRJ-02: No materiality assessment

**High**, project and change, planned for Phase 6, status: **open**

- **Today:** Missing.
- **Expected:** Configurable questions whose result says which assessments are needed, and why.
- **Why it matters:** It decides how much governance a project gets.
- **Consequence:** Every project is treated alike.
- **Fix:** Stored, versioned questions and an explained result.
- **How:** As with risk methods: pure function, method with a version.
- **Depends on:** G-PRJ-01
- **Accepted when:** The result names the answers that decided it.
- **Test:** Two projects, and the same project under two methods.

### G-ISS-01: Problems are detected, not managed

**High**, issues and exceptions, planned for Phase 7, status: **open**

- **Today:** 'Investigations' lists what the rules find. Nobody can take one on, set a date, record a cause or close it. 'Record as finding' stores a copy.
- **Expected:** Issues with an owner, cause, plan, date, evidence, validation and closure by somebody else.
- **Why it matters:** Finding is the smaller half of the work.
- **Consequence:** Nothing shows that a problem was ever solved by a person.
- **Fix:** Issue workflow.
- **How:** Issue records in Phase 1, workflow in Phase 7.
- **Depends on:** G-ARC-03
- **Accepted when:** An issue cannot be closed without accepted evidence and a second person.
- **Test:** Closing without evidence, and by the person who did the work.

### G-ISS-02: No exceptions

**High**, issues and exceptions, planned for Phase 7, status: **partly**

- **Today:** Missing. An approval of a permission can have an end date, which is the nearest thing.
- **Expected:** Exceptions with reason, scope, approval, compensating controls and expiry, and a reaction when they expire while the exposure remains.
- **Why it matters:** Expired exceptions are a frequent audit finding.
- **Consequence:** The critical scenario of the brief cannot be shown.
- **Fix:** Exception records and their lifecycle.
- **How:** Record and expiry check in Phase 1, decisions and escalation in Phase 7. 'Expired' is calculated from the date, never stored.
- **Depends on:** G-ARC-01
- **Accepted when:** An expired exception with a remaining exposure names the exposure and the accountable person.
- **Test:** Before, on and after the last day; compensating control without evidence.
- **Shown by:** `tests/test_governance_bank.py`: the last day and the day after, the exposure, the person and the compensating control. Requesting, approving and renewing are missing.
<!-- end -->
