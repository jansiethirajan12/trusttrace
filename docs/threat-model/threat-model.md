# Threat model

## A. Threats TrustTrace analyses

| Threat | How it is modelled |
|---|---|
| Hijacked AI agent (for example, by prompt injection) | Attacker controls the identity and can use all its effective authority |
| Stolen credential | Attacker acts as the credential's subject |
| Over-delegation | A child agent holds authority nobody approved for it |
| Application takeover | Admin or deploy on an app gives control of the account it runs as |
| Risky planned change | The change is applied to a copy, then every affected identity is rehearsed before and after |
| Compromised vendor | Attacker controls the vendor's integration identity |

Out of scope: software exploits, network-level attacks and social engineering. A path means *the permissions allow it*,
never *this is exploitable*.

## B. Threats to TrustTrace itself

| Threat | Mitigation | Remaining risk |
|---|---|---|
| Forged or missing logs | Evidence and confidence attached to every relationship | False logs give false conclusions; sources must be protected |
| Source records edited | Database triggers refuse changes; a hash per stored company exposes them if the triggers are bypassed, and then nothing is calculated from it (503) | Whoever can also change the hash is noticed only through findings recorded earlier. Changes made before storing are invisible |
| Ledger edited | Database trigger refuses changes; hash chain exposes them if the trigger is bypassed | Someone with full write access could rebuild the whole chain. Keep the head hash somewhere else |
| Prompt injection through log or registry text | The model has no tools and cannot record findings; code checks every part of every sentence against its cited facts, including invented incidents, reversed statements and look-alike letters | Misleading wording is still possible |
| Company data sent to an outside model | Off unless configured; the website says so before anything is sent; the Ollama address must be this computer | Whoever configures Claude decides this for all users |
| Assistant used to run up costs | Only analysts and admins may ask; two questions at a time; every question is counted in the audit log | No limit per user; set a spending limit with the provider |
| Attacker reads TrustTrace's own map | Every endpoint except login and health needs a login; three roles | It is a high-value target. No HTTPS yet, so keep it on one computer |
| Hostile or oversized requests | Requests over 1 MB and text the database cannot store are refused; every input has a type and a limit | No limit on how many requests one person may send |
| One strange log line blinds the analysis | Unknown names, actions and kinds of event are kept and reported, and never stop it | False but well-formed lines are believed |
| Password guessing | Slow hashes, lock after five failures, all attempts audited | An attacker can lock a name on purpose |
| Forged or stolen token | Fixed signing algorithm, short lifetime, revoked by disabling the account or changing the password | A stolen token works until then |
| Malicious script steals the login | Token in an HttpOnly cookie; page rules block foreign scripts | Inline scripts must be allowed, so a script injected into a page could still act as the user |
| Another website sends requests in a user's name | Origin check on everything that starts something; SameSite=Strict cookie | Relies on the browser sending a truthful Origin |
| Plan written to look harmless | Unknown names are refused; documents cannot outweigh facts | Whatever a plan leaves out, and false claims of approval, are not detected |
| A dangerous change split into harmless pieces | Up to ten projects can be assessed together; the answer names the ones it takes | Somebody has to ask, and only stored projects can be combined |
| Invented finding | The server records only findings it calculated itself | False source data still gives false findings |
| Policy file weakened | Every assessment records a hash of the policy that judged it | Whoever can edit `policies/` decides the verdicts; review changes to it like code |
| Policy server down or manipulated | No answer means no verdict; malformed answers are refused | The connection to OPA is not encrypted or signed; keep it on the same private network |
| Personal data in logs or traces | Only address patterns, usernames and outcomes are written; input never is | The full text of an unexpected error is in the log, so protect the log |
| Exported package leaks | Every export is in the audit log | A downloaded file is out of our control |
| Exported package altered | Its hash exposes a changed finding; changed, removed and added source records are noticed too | Who exported it, when, and what it says about the rest of the ledger are covered by no hash; the package says so. Entries recorded before record hashes existed do not cover their source records |
| Hostile names inside a PDF | All text is escaped before it is drawn | - |
| Break-in through a container | No root, read-only files, no extra rights, ports only on this computer | The database container keeps its normal rights |
| A rehearsal is made to look harmless by switching attack rules off | The answer names every rule left out, the audit log keeps it, and only a full rehearsal can be recorded as a finding | Whoever sees only a screenshot may miss the sentence |
| Experiments used to overload the computer, or to run commands | Only numbers within limits are accepted, one experiment runs at a time and is stopped after ten minutes; the process gets no passwords | One user can keep the place occupied for others |
| Recommendation applied blindly | Simulation only; no code path changes a real system | A human can still misapply advice |
