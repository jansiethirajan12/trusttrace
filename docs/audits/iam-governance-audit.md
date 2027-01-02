# Identity and access governance audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md).

| Asked for | Today |
|---|---|
| Service accounts, workloads, AI agents | Yes, with running copies of agents |
| Delegation, inheritance, origin of a right | Yes, the strongest part (Authority DNA) |
| Excessive, unapproved and orphaned access | Yes |
| Dormant access | Credentials only, not people |
| Expiry | Credentials and approvals |
| Employee, contractor, administrator, third-party person | No, all are `human` |
| Joiner, mover, leaver; requests; reviews; emergency access | No |
| Segregation of duties | No |
| Role-based and attribute-based access | Only for TrustTrace's own three roles |

The existing engine explains *what authority is*. Governance adds *what it should be, and who decided*.

<!-- gaps G-IAM -->
### G-IAM-01: People have no employment type, team or manager

**High**, identity and access, planned for Phase 1, status: **partly**

- **Today:** All 40 people are simply `human`. The team is a word in the field `purpose`. Employee, contractor, administrator and third-party person look the same.
- **Expected:** Identity types that matter for governance, with department and status.
- **Why it matters:** Rules differ: a contractor's access must end with the contract.
- **Consequence:** Joiner, mover and leaver rules have nothing to work with.
- **Fix:** Identity records with type, department, status and a mark for privileged ones.
- **How:** Part of the core model.
- **Depends on:** G-ARC-01
- **Accepted when:** All required identity types can be stored and told apart.
- **Test:** Store one of each; an unknown type is refused.
- **Shown by:** `tests/test_governance_records.py`: all eight types are stored and told apart. Line managers are still missing; they are needed for joiners, movers and leavers (G-IAM-02).

### G-IAM-02: No joiner, mover and leaver process

**High**, identity and access, planned for Phase 2, status: **open**

- **Today:** Identities exist or do not. Nothing happens when somebody changes team or leaves.
- **Expected:** A move shows what to remove, keep and request, with reasons and approvals.
- **Why it matters:** Access collected over several jobs is the classic cause of excessive rights.
- **Consequence:** The mover example of the brief (Payments to Technology Operations) cannot be shown.
- **Fix:** Lifecycle events that compare access with the role's needs.
- **How:** Roles with expected access; a pure function returns remove, keep, request.
- **Depends on:** G-IAM-01, G-IAM-03
- **Accepted when:** The mover example lists all eleven points of the brief.
- **Test:** Mover, leaver with open access, joiner without approval.

### G-IAM-03: No business roles, access requests or reviews

**High**, identity and access, planned for Phase 2, status: **open**

- **Today:** Permissions are single grants with an optional approval. There is no role, request, temporary or emergency access, and no recertification.
- **Expected:** Role-based access with attribute conditions, requests with approval, time limits, emergency access and periodic review.
- **Why it matters:** This is the daily work of access governance.
- **Consequence:** The system can say that access is unapproved, not how it should have been granted.
- **Fix:** Access governance on top of the existing grants.
- **How:** Role, request and review records that refer to grants; approval by somebody other than the requester.
- **Depends on:** G-ARC-01
- **Accepted when:** Nobody can approve their own request, and temporary access ends by itself.
- **Test:** Self-approval, expiry, rejected review, emergency access without later review.

### G-IAM-04: No segregation of duties

**High**, identity and access, planned for Phase 2, status: **open**

- **Today:** No rule says which permissions must not be held together. Trust Debt finds risky combinations, but only by attack routes.
- **Expected:** Configurable conflicts, such as creating and releasing the same payment, found for direct and delegated rights.
- **Why it matters:** A standard control against fraud in payments.
- **Consequence:** One person or agent could hold both halves of a payment without notice.
- **Fix:** Conflict rules applied to effective authority.
- **How:** Pairs of duties; reuse `effective_authority`, so rights passed on by agents count.
- **Depends on:** G-IAM-03
- **Accepted when:** A conflict that exists only through delegation is found, with both routes.
- **Test:** Direct, delegated, and a harmless pair that must not be reported.
<!-- end -->
