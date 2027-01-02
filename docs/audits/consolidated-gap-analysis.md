# All gaps

Written from [gaps.toml](gaps.toml), which holds all details. Each audit page shows the gaps of its area.

**Severity.** Critical: the purpose of the platform cannot be met without it. High: a wrong or missing answer in a main task, or a real security hole.
Medium: limits who can use or trust it. Low: small effect. Enhancement: nice to have.

**Status.** *open*; *partly*: a part works, the rest has a later phase; *fixed*: built, and its test passes; *verified*: also checked in a second way, on
the running system. Code alone changes nothing here, and a status other than *open* must name its proof. "Verified" does not mean an outside party.

<!-- summary -->
| Severity | open | partly | fixed | verified |
|---|---|---|---|---|
| Critical | 0 | 0 | 3 | 0 |
| High | 6 | 1 | 14 | 0 |
| Medium | 10 | 1 | 2 | 0 |
| Low | 3 | 0 | 0 | 0 |
| Enhancement | 0 | 0 | 0 | 0 |

| Gap | Severity | What | Phase | Status |
|---|---|---|---|---|
| G-ARC-01 | Critical | No shared record of the organisation | 1 | fixed |
| G-RSK-01 | Critical | No risk assessment | 3 | fixed |
| G-BMC-01 | Critical | No controls | 4 | fixed |
| G-APP-01 | High | Applications have one owner and no business context | 1 | fixed |
| G-ARC-02 | High | Everything assumes exactly one company | 1 | fixed |
| G-ARC-03 | High | Stored records cannot be changed, only replaced as a whole | 1 | fixed |
| G-EVI-01 | High | Evidence means log lines only | 1 | fixed |
| G-EVI-02 | High | Ownership has no history | 1 | fixed |
| G-IAM-01 | High | People have no employment type, team or manager | 1 | fixed |
| G-SEC-01 | High | The limit for wrong passwords can be passed by sending them at once | 1 | fixed |
| G-IAM-02 | High | No joiner, mover and leaver process | 2 | fixed |
| G-IAM-03 | High | No business roles, access requests or reviews | 2 | fixed |
| G-IAM-04 | High | No segregation of duties | 2 | fixed |
| G-RSK-02 | High | No configurable method or appetite | 3 | fixed |
| G-RSK-03 | High | Accepting a risk cannot be expressed | 3 | fixed |
| G-BMC-02 | High | Design and operating effectiveness cannot be told apart | 4 | fixed |
| G-BMC-03 | High | Missing evidence has no state of its own | 4 | fixed |
| G-IAM-05 | High | Every analyst may change owners and line managers | 5 | open |
| G-PRJ-01 | High | Projects are assessed only for access | 6 | open |
| G-PRJ-02 | High | No materiality assessment | 6 | open |
| G-ISS-01 | High | Problems are detected, not managed | 7 | open |
| G-ISS-02 | High | No exceptions | 7 | partly |
| G-REC-01 | High | Nothing shows banking knowledge | 13 | open |
| G-UX-01 | High | The screens speak to security researchers | 13 | open |
| G-SEC-02 | Medium | Logging out does not end the login on the server | 2 | fixed |
| G-SEC-05 | Medium | A login is not tied to an organisation | 2 | fixed |
| G-APP-02 | Medium | No impact analysis across governance | 5 | open |
| G-EVI-06 | Medium | The second reach program misses a rare case | 5 | open |
| G-RES-01 | Medium | Business services have no recovery requirements | 8 | open |
| G-TPR-01 | Medium | A third party is only a name | 8 | partly |
| G-EVI-03 | Medium | Exported packages are not signed | 11 | open |
| G-EVI-04 | Medium | No data from outside | 11 | open |
| G-EVI-05 | Medium | Missing approval records look like missing approvals | 11 | open |
| G-REC-03 | Medium | All checks were made by the project itself | 12 | open |
| G-REC-02 | Medium | Visitors cannot try it | 13 | open |
| G-SEC-03 | Medium | No general limit on requests | 13 | open |
| G-SEC-04 | Medium | No HTTPS and no second login factor | 13 | open |
| G-ARC-04 | Low | All work is done inside the request | 7 | open |
| G-UX-02 | Low | No screens for users and the audit log | 13 | open |
| G-SEC-06 | Low | One dependency has a known defect without a correction | 14 | open |
<!-- end -->
