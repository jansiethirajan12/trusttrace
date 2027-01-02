# Application governance, third parties and resilience audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md).

| Asked for | Today |
|---|---|
| Inventory, criticality, data, dependencies | 20 systems, their data, services and accounts |
| Ownership | One owner per system |
| Lifecycle | Active or decommissioned |
| Third parties | Five names, each with one account |
| Services reached by an attack | Yes, simulated and labelled as such |
| Technology, hosting, recovery, control coverage | No |

<!-- gaps G-APP G-TPR G-RES -->
### G-APP-01: Applications have one owner and no business context

**High**, application governance, planned for Phase 1, status: **fixed**

- **Today:** A system has one `owner`, a criticality from 1 to 5, and a status active or decommissioned.
- **Expected:** Separate business, application and technical owners, purpose, data class, hosting and a lifecycle.
- **Why it matters:** Different people answer for the use and for the operation.
- **Consequence:** Nobody knows whom to ask for a decision.
- **Fix:** Application records with owners by role.
- **How:** Fields and ownership in Phase 1, lifecycle rules and impact analysis in Phase 5.
- **Depends on:** G-ARC-01, G-EVI-02
- **Accepted when:** Each ownership role is recorded apart, and a missing one is reported.
- **Test:** An application without a technical owner appears as a question.
- **Shown by:** `tests/test_governance_bank.py`: the application without a technical owner is found. `tests/test_api_governance.py`: each role is listed apart.

### G-APP-02: No impact analysis across governance

**Medium**, application governance, planned for Phase 5, status: **open**

- **Today:** The Security Change Lab shows what a planned change does to permissions and attack routes. Controls, risks and required approvals are not part of it.
- **Expected:** A change lists affected identities, controls, risks, third parties, services, and what to reassess.
- **Why it matters:** That list is what an application owner needs before agreeing.
- **Consequence:** A change could make an assessment worthless without notice.
- **Fix:** Follow the connections of the changed application.
- **How:** Reuse the trace of Phase 1 and the existing Change Lab.
- **Depends on:** G-APP-01
- **Accepted when:** Each affected record shows the chain that leads to it.
- **Test:** Change one application of the bank and compare with a list made by hand.

### G-TPR-01: A third party is only a name

**Medium**, third parties, planned for Phase 8, status: **partly**

- **Today:** Five vendors, each connected to one account. No owner, service, data access, assessment or exit plan.
- **Expected:** Third parties with owner, service, criticality, assessments, review dates and what depends on them.
- **Why it matters:** Banks depend on few providers for many things.
- **Consequence:** Concentration and outdated assessments stay invisible.
- **Fix:** Third-party records and checks.
- **How:** Records in Phase 1, assessments and concentration in Phase 8.
- **Depends on:** G-ARC-01
- **Accepted when:** A provider shows every service that would be affected without it.
- **Test:** Trace from a provider to its business services.
- **Shown by:** `tests/test_governance_bank.py`: from a provider to the business services it could affect. Assessments and exit plans are missing.

### G-RES-01: Business services have no recovery requirements

**Medium**, resilience, planned for Phase 8, status: **open**

- **Today:** Services have a criticality and the systems they need. Rehearsals already show which services an attack reaches.
- **Expected:** Recovery targets, single points of failure and coverage by controls.
- **Why it matters:** It turns a technical finding into a business consequence.
- **Consequence:** 'Critical' stays an unexplained number.
- **Fix:** Recovery requirements and a dependency check.
- **How:** Extend service records; find single points with the existing graph.
- **Depends on:** G-ARC-01
- **Accepted when:** Each critical service shows what it cannot do without.
- **Test:** A service with and without a second provider.
<!-- end -->
