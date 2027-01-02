# Business management controls and control assurance audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md).

There is no control inventory, no testing, no deficiency and no compensating control. The project handles one related question well: it never turns a guess
into a fact. The same care is needed here, where *not proven* must not become *failed* or *effective*.

<!-- gaps G-BMC -->
### G-BMC-01: No controls

**Critical**, controls, planned for Phase 4, status: **fixed**

- **Today:** The only 'control' is the monitored share of an identity's activity, one number.
- **Expected:** An inventory with objective, type, owner, frequency, covered applications, risks and required evidence.
- **Why it matters:** Without controls there is no residual risk and nothing to assure.
- **Consequence:** Half of the intended subject is missing.
- **Fix:** Control records in Phase 1, assurance in Phase 4.
- **How:** Control connected to risks and applications; testing added as its own records.
- **Depends on:** G-ARC-01
- **Accepted when:** A control without an owner, risk or evidence is listed as a question.
- **Test:** Inventory, connections and open questions of the bank.
- **Shown by:** `tests/test_governance_bank.py`: controls without an owner, a risk or accepted evidence are found. `tests/test_control_rules.py`: exactly the planted gaps in their assurance are found, and nothing else.

### G-BMC-02: Design and operating effectiveness cannot be told apart

**High**, controls, planned for Phase 4, status: **fixed**

- **Today:** Neither exists.
- **Expected:** Two separate conclusions, each with a tester, a period, a sample and evidence.
- **Why it matters:** A well designed control that nobody performs protects nothing.
- **Consequence:** A policy document could be mistaken for a working control.
- **Fix:** Control tests of two kinds.
- **How:** No overall 'effective' field; the conclusion is calculated from tests and accepted evidence.
- **Depends on:** G-BMC-01, G-EVI-01
- **Accepted when:** A control cannot be called effective without an accepted operating test for the period.
- **Test:** Good design and failed operation; good design and no test.
- **Shown by:** `tests/test_control_rules.py`: good design with failed operation, good design without a test, and the other way round. None of them may lower a risk. `tests/test_control_records.py`: nobody confirms their own test, also in the database itself.

### G-BMC-03: Missing evidence has no state of its own

**High**, controls, planned for Phase 4, status: **fixed**

- **Today:** Planned projects have documents that are 'present' or 'missing'. Nothing between.
- **Expected:** Confirmed failure, missing, incomplete, insufficiently tested and unverified are different answers.
- **Why it matters:** Absence of proof is not proof of failure, and not of success either.
- **Consequence:** Wrong conclusions in both directions.
- **Fix:** Evidence states, and a conclusion that says why.
- **How:** States on evidence records in Phase 1, the conclusion in Phase 4.
- **Depends on:** G-EVI-01
- **Accepted when:** The privileged-access review with incomplete evidence is 'not concluded', with the next step.
- **Test:** One case for each of the five answers.
- **Shown by:** `tests/test_control_rules.py`: one case for each of the five answers, and the privileged-access review is 'not concluded' with the next step. `frontend/src/tests/controls.test.tsx`: the page does not call it a failure.
<!-- end -->
