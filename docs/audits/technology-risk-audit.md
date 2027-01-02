# Technology risk audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md).

None of these exists as a record or calculation: inherent risk, residual risk, appetite, tolerance, treatment, acceptance, owner, escalation. The
nearest things are *Trust Debt* (points for open problems over time) and *exposure* (what an attacker could reach). Both are technical measures. They can
support a risk assessment, and must not be renamed into one.

<!-- gaps G-RSK -->
### G-RSK-01: No risk assessment

**Critical**, technology risk, planned for Phase 3, status: **fixed**

- **Today:** `Trust Debt` and `exposure` are technical measures in points. There is no risk with a cause, event, impact, owner, rating or treatment. The word 'risk' appears in the interface, a risk record does not exist.
- **Expected:** Risks with inherent and residual rating, owner, appetite, treatment and monitoring.
- **Why it matters:** This is the central subject of the intended role.
- **Consequence:** A risk officer finds findings, but nothing to decide on.
- **Fix:** A risk assessment engine.
- **How:** Risk records in Phase 1, rating in Phase 3 as a pure function with an explanation.
- **Depends on:** G-ARC-01, G-BMC-01
- **Accepted when:** Inherent and residual risk are separate values, and each explains itself.
- **Test:** Same risk with effective, failed and untested controls.
- **Shown by:** `tests/test_risk_method.py`: one risk with working, failed and untested controls, and every combination against a second calculation. `tests/test_risk_bank.py`: the stored ratings follow from their own method.

### G-RSK-02: No configurable method or appetite

**High**, technology risk, planned for Phase 3, status: **fixed**

- **Today:** Limits are constants in `config.py`. Nobody can change a scale, matrix or threshold without a new version.
- **Expected:** An administrator sets scales, matrix, thresholds, appetite and escalation. Each rating names the method it used.
- **Why it matters:** Every bank has its own method. A fixed one would pretend to be a standard.
- **Consequence:** The ratings would be arbitrary.
- **Fix:** Stored, versioned methods.
- **How:** A method is a record with a version; old ratings keep the version they used.
- **Depends on:** G-RSK-01
- **Accepted when:** Changing the method does not change old ratings, and the page says which ones are out of date.
- **Test:** Two methods, one risk, two explained results.
- **Shown by:** `tests/test_risk_method.py`: two methods, one risk, two explained results. `tests/test_risk_records.py`: a new method changes no old rating and marks it as out of date, and the database refuses to rewrite a method.

### G-RSK-03: Accepting a risk cannot be expressed

**High**, technology risk, planned for Phase 3, status: **fixed**

- **Today:** No acceptance, treatment or escalation exists. A finding stays open until the data changes.
- **Expected:** Acceptance by an entitled owner, for a limited time, and never shown as a solution.
- **Why it matters:** Accepting and fixing are different decisions with different responsibility.
- **Consequence:** Known exposure and overlooked exposure look alike.
- **Fix:** Treatment decisions with an owner and an end date.
- **How:** Decision records; the entitled level depends on the residual rating.
- **Depends on:** G-RSK-01
- **Accepted when:** An accepted risk stays visible with its full residual rating.
- **Test:** Acceptance by a person without authority is refused.
- **Shown by:** `tests/test_risk_records.py`: acceptance without authority is refused, nobody may accept a critical risk, and an accepted risk keeps its rating. `tests/test_api_risks.py`: also after the time is over.
<!-- end -->
