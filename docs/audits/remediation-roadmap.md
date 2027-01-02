# Roadmap

The order follows the brief. A phase starts only when the one before has passed its own criteria. Dates are left out on purpose: they would be guesses.

| Phase | Result | Main gaps closed |
|---|---|---|
| 0 | This audit | |
| 1 | One connected record of Halden Bank, with owners over time and open questions | G-ARC-01 to 03, G-EVI-01, G-EVI-02, G-IAM-01, G-APP-01, G-SEC-01 |
| 2 | Joiner, mover, leaver; roles, requests, reviews; segregation of duties | G-IAM-02 to 04, G-SEC-02, G-SEC-05 |
| 3 | Risk assessments with a configurable, explained method | G-RSK |
| 4 | Control testing: design apart from operation, evidence states | G-BMC |
| 5 | Application lifecycle, impact of a change, approved transfers of ownership | G-APP, G-IAM-05 |
| 6 | Materiality, assessments, approvals, go-live blockers | G-PRJ |
| 7 | Issues, exceptions, escalation, confirmed remediation | G-ISS, G-ARC-04 |
| 8 | Third parties and resilience | G-TPR, G-RES |
| 9 | Authority DNA, rehearsal and time machine for the bank | existing engines on new data |
| 10 | Permission firewall for AI agents, confused deputy | existing delegation analysis |
| 11 | AWS formats, import, signed packages, approval states | G-EVI-03 to 05 |
| 12 | Blind tests | G-REC-03 |
| 13 | Navigation, guided tour, competency explorer, read-only demo | G-UX, G-REC, G-SEC-03, G-SEC-04 |
| 14 | Final audit, compared with this one | G-SEC-06 |

Finished, with what was checked: [Phase 1](phase-1-acceptance.md), [Phase 2](phase-2-acceptance.md), [Phase 3](phase-3-acceptance.md),
[Phase 4](phase-4-acceptance.md).

## Risks of the plan
- **Breadth over depth.** Fourteen phases can end as many shallow screens. So each phase must work from data to screen before the next one starts.
- **Two sets of data.** The bank's governance records and the access data of the trust engines must share their ids, or they will contradict each other.
- **Looking like a real standard.** All scales and rules are examples, configurable, and labelled as made up.
