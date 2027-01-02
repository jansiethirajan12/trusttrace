# Recruiter credibility audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md). Read as somebody hiring for technology risk, access governance,
control assurance or project delivery in a bank. This is one reader's judgement, not a measurement.

| | 1 to 10 | Why |
|---|---|---|
| Technical depth | 8 | Own engines, checked against second calculations |
| Banking understanding | 2 | A freight company |
| Access governance | 5 | Authority yes, process no |
| Technology risk | 2 | No risks |
| Control assurance | 1 | No controls |
| Application governance | 3 | A list and its dependencies |
| Project lifecycle | 3 | One gate near the end |
| Evidence and accountability | 7 | Strong for log evidence, nobody signs a decision |
| Engineering quality | 8 | Tests, migrations, automatic checks, small commits |
| Security | 7 | Good basics, one real hole in the login limit |
| Innovation | 7 | Breach rehearsal and smallest fix |
| Demonstration | 6 | Script and pictures, nothing to click |
| Presentation | 7 | Clear, but for another audience |

Every value below 8 has its gaps in the [consolidated list](consolidated-gap-analysis.md), with what has to exist before it may rise.

**Fully built and tested:** discovery, Authority DNA, drift, rehearsal, containment, evidence ledger, change gates, experiments.
**Built, not validated by others:** all of them, see G-REC-03. **Not built:** everything listed as Critical.

<!-- gaps G-REC -->
### G-REC-01: Nothing shows banking knowledge

**High**, recruiter credibility, planned for Phase 13, status: **open**

- **Today:** The fictional company moves freight. No bank process, role or document appears.
- **Expected:** One connected bank story, and a page that leads from each competence to the working feature, its test and its limits.
- **Why it matters:** The reader compares with a job description.
- **Consequence:** Strong engineering, unclear fit.
- **Fix:** Halden Bank, then the competency explorer.
- **How:** The bank from Phase 1 on; the explorer only once the features exist.
- **Depends on:** G-ARC-01
- **Accepted when:** Each claim links to a feature and a test.
- **Test:** A test that follows those links.

### G-REC-02: Visitors cannot try it

**Medium**, recruiter credibility, planned for Phase 13, status: **open**

- **Today:** Pictures and a script in the repository. Trying it needs Docker and ten minutes.
- **Expected:** A public, read-only demo and a short video.
- **Why it matters:** Few recruiters install anything.
- **Consequence:** Most will only see pictures.
- **Fix:** Read-only demo.
- **How:** A build that holds only synthetic data and no write requests; hosting is the owner's decision.
- **Depends on:** G-SEC-03, G-SEC-04
- **Accepted when:** No request can change anything, and limits apply.
- **Test:** All write requests tried against the demo.

### G-REC-03: All checks were made by the project itself

**Medium**, recruiter credibility, planned for Phase 12, status: **open**

- **Today:** Generator, rules, answer key and audits come from the same hand. All documents say so.
- **Expected:** Scenarios from others, whose solution the system does not know.
- **Why it matters:** It is the strongest objection to the results.
- **Consequence:** High detection rates convince nobody by themselves.
- **Fix:** Blind test kit.
- **How:** Sealed answer files, compared only after the analysis is stored.
- **Depends on:** G-EVI-04
- **Accepted when:** Results are reported including what was missed.
- **Test:** At least one case that must be missed, and is reported as missed.
<!-- end -->
