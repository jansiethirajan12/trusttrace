# Cybersecurity audit

**Subject:** commit `4bcff96`. Part of the [initial audit](initial-project-audit.md). Not a penetration test by a third party.

| Checked | Result |
|---|---|
| Passwords | scrypt with salt, at least 12 characters, never in logs |
| Tokens | In a cookie scripts cannot read; role changes work at once |
| Authorisation | Every request checks a login except login and health; tested from the list of requests |
| Injection, scripts, foreign sites | No SQL from text, no raw HTML, a content policy, requests from other websites refused |
| Server-side requests | The only outgoing calls go to the policy server and an optional model, both set by the operator |
| Uploads | There are none |
| Secrets | From the environment; a test searches the project for keys |
| Who may do what | Three roles. No separation between the person who proposes and the one who approves, because nothing is approved yet |

<!-- gaps G-SEC -->
### G-SEC-01: The limit for wrong passwords can be passed by sending them at once

**High**, cybersecurity, planned for Phase 1, status: **fixed**

- **Today:** After 5 wrong passwords a name is locked for 15 minutes. Measured: 20 wrong passwords sent at the same moment were all checked. Failures are counted before the slow password check and stored after it.
- **Expected:** No more than 5 answers in 15 minutes, however they are sent.
- **Why it matters:** The lock is the only protection against guessing.
- **Consequence:** An attacker gets many times more guesses than intended.
- **Fix:** Count again after the check, one attempt at a time.
- **How:** A database lock per name around 'count, then record'.
- **Depends on:** none
- **Accepted when:** 20 simultaneous wrong passwords give at most 5 answers; the others are told to wait.
- **Test:** Send 20 at once, on SQLite and PostgreSQL.
- **Shown by:** `tests/test_accounts.py`: 20 at once give 5 answers, on SQLite, on PostgreSQL, and on PostgreSQL as if several API processes were running.

### G-SEC-02: Logging out does not end the login on the server

**Medium**, cybersecurity, planned for Phase 2, status: **fixed**

- **Today:** The website deletes its cookie. The API has no logout, so a copied token works until it runs out.
- **Expected:** After logging out, the token is worthless.
- **Why it matters:** Somebody who suspects theft logs out, and believes that helps.
- **Consequence:** A stolen token stays usable for its remaining lifetime.
- **Fix:** A logout request that ends the account's tokens.
- **How:** Raise `token_version`, as a password change already does.
- **Depends on:** none
- **Accepted when:** A request with the old token is refused with 401 after logout.
- **Test:** Log in, log out, repeat a request with the old token.
- **Shown by:** `tests/test_api_access_governance.py`: after logging out, the old token gets 401, and other accounts are not affected. `session.test.ts`: the website calls it, and still logs out if the API is down.

### G-SEC-03: No general limit on requests

**Medium**, cybersecurity, planned for Phase 13, status: **open**

- **Today:** Only logins are limited. Measured: 300 requests in a row by one person were all answered.
- **Expected:** A limit per person and per address, stricter for expensive simulations.
- **Why it matters:** Harmless on one computer, not for a public demo.
- **Consequence:** One visitor can make the demo unusable for the others.
- **Fix:** Rate limits in front of the API.
- **How:** Counter per account and address in the existing `limits` layer, or in the proxy of the demo.
- **Depends on:** none
- **Accepted when:** Requests over the limit get 429 and a waiting time.
- **Test:** Exceed the limit with one account while a second one still gets answers.

### G-SEC-04: No HTTPS and no second login factor

**Medium**, cybersecurity, planned for Phase 13, status: **open**

- **Today:** Everything listens on this computer only, without encryption. Login is name and password.
- **Expected:** HTTPS wherever it is reachable from outside; single sign-on or a second factor for real use.
- **Why it matters:** Passwords would travel readably.
- **Consequence:** It must not be put on a public address as it is.
- **Fix:** HTTPS in front of the demo. Single sign-on stays a documented limit.
- **How:** A reverse proxy in the demo deployment; the cookie is then marked `secure` automatically.
- **Depends on:** none
- **Accepted when:** The demo answers only over HTTPS and its cookie is marked `secure`.
- **Test:** Read the headers of the deployed demo.

### G-SEC-05: A login is not tied to an organisation

**Medium**, cybersecurity, planned for Phase 2, status: **fixed**

- **Today:** Roles are viewer, analyst and administrator for the whole system. Every login sees every stored company.
- **Expected:** An account sees only the organisations it belongs to.
- **Why it matters:** Tenant isolation is a basic expectation once there is more than one organisation.
- **Consequence:** With real data, one client would see another's records.
- **Fix:** Membership of accounts in organisations, checked in one place.
- **How:** A membership table, and a check in `api/guard.py` used by all governance requests.
- **Depends on:** G-ARC-02
- **Accepted when:** A request for a foreign organisation is answered as if it did not exist.
- **Test:** Every governance request tried by a member of another organisation.
- **Shown by:** `tests/test_api_access_governance.py`: every governance request is tried for a foreign organisation and for one that does not exist; the answers are the same. New requests are included by themselves.

### G-SEC-06: One dependency has a known defect without a correction

**Low**, cybersecurity, planned for Phase 14, status: **open**

- **Today:** `pip-audit`: Pillow 13.0.0, CVE-2026-137940 (a crash when calculating with crafted images). It is installed by the PDF library. TrustTrace opens no images and never calls that function. `npm audit`: none.
- **Expected:** No known defect, or a stated reason why it cannot be reached.
- **Why it matters:** Reviewers look at this first.
- **Consequence:** None today; it would matter if uploaded images were ever processed.
- **Fix:** Update when a corrected version exists.
- **How:** Run `pip-audit` and `npm audit` in the automatic checks.
- **Depends on:** none
- **Accepted when:** The checks report new defects by themselves.
- **Test:** The scan in the workflow.
<!-- end -->
