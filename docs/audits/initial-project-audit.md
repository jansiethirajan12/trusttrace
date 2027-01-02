# Initial audit: is TrustTrace a technology risk platform for a bank?

**Date:** 2 January 2027. **Subject:** commit `4bcff96`, before any change. **Auditor:** the project itself, not an outside party.

**Answer: not yet.** It is a sound research tool about who holds power in a company's systems. Risks, controls, issues and exceptions, the daily
work of technology risk in a bank, do not exist in it. What does exist is tested, and worth building on.

| Area | Page | In one sentence |
|---|---|---|
| Architecture | [architecture-audit](architecture-audit.md) | Clean engines, but made for one unchangeable company |
| Cybersecurity | [cybersecurity-audit](cybersecurity-audit.md) | Good basics. The login limit can be passed |
| Identity and access | [iam-governance-audit](iam-governance-audit.md) | Explains authority very well, does not govern it |
| Technology risk | [technology-risk-audit](technology-risk-audit.md) | Measures exposure, knows no risks |
| Controls | [bmc-control-assurance-audit](bmc-control-assurance-audit.md) | Missing |
| Applications | [application-governance-audit](application-governance-audit.md) | A list with one owner each |
| Projects, issues, exceptions | [project-governance-audit](project-governance-audit.md) | Security gates only |
| Evidence | [evidence-integrity-audit](evidence-integrity-audit.md) | Well protected log evidence, no control evidence |
| Experience | [ux-audit](ux-audit.md) | Made for security researchers |
| Credibility | [recruiter-credibility-audit](recruiter-credibility-audit.md) | Strong engineering, little banking |

All gaps: [consolidated-gap-analysis](consolidated-gap-analysis.md). What happens next: [remediation-roadmap](remediation-roadmap.md).
Earlier audits, about the security engines: [Phase 1](phase-1/README.md), [Phase 2](phase-2/README.md), [Phase 3](phase-3/README.md).

## How it was checked
- All code, tables, requests and screens were read.
- Backend tests with SQLite: 895 passed. 221 were skipped here because they need PostgreSQL or the policy server; GitHub ran them for this commit.
- Website tests: 89 passed.
- `pip-audit` found one defect in a package, `npm audit` none.
- Ten suspicions were tried on a running copy of the API. One became a High finding (G-SEC-01).

## Does what exists work?
| Question | Result |
|---|---|
| Are buttons connected to actions? | Yes. The browser test uses 24 workflows; no placeholder screen was found |
| Do forms check their input? | Yes, in the API; unknown fields are refused |
| Is saving real? | Yes, for findings, experiments, users and snapshots. A typed project plan is **not** stored, and the screen says so |
| Are there invented statistics? | No. Research numbers are compared with stored results by a test |
| Dead ends? | A finding can be recorded but never worked on (G-ISS-01). Users and the audit log have no screen (G-UX-02) |

## What is kept
Engines without side effects, provenance labels, append-only ledger and audit log, snapshots with hashes, OPA for gates, the checked assistant, and
Halden Freight with its research. None of it stands in the way, so nothing is rewritten.
