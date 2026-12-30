# The five-minute demo

**The story:** a forgotten AI agent holds administrator power over a payment system. Nobody registered it and nobody approved it.
TrustTrace finds it, explains it, and shows the smallest fix that stops no known work.

Everything here is fictional. `frontend/e2e/demo.mjs` clicks through exactly these steps and stops if a number below is no longer true.

## Before you start (ten minutes earlier)
1. Start Docker Desktop, then the system, as described in the [README](../../README.md).
2. Log in at http://127.0.0.1:3000 as an analyst or administrator. Viewers cannot record a finding, and step 5 needs that.
3. Go through the five steps once. Then open **Trust Universe** again.
4. Keep the [pictures](pictures) open in a second window, in case something does not start.

## The five steps

### 1. Discover (45 seconds)
**Click:** Trust Universe. Point at the whole map. Then type `ledger-sweeper` into the search field and click its box.

**Say:** "This is Halden Freight, a made-up logistics company with 148 registered items. The registry lists what *should* exist. The logs show what is
*really* active. This AI agent acted 150 times, and the registry has never heard of it. It has no owner."

**Why it matters:** you cannot review an account that is on no list.

### 2. Investigate (75 seconds)
**Click:** Trace its authority. Scroll down to "Where app:payments-core#admin came from".

**Say:** "It is an administrator of the payment system. How? A person is accountable for the first agent, and that agent has an approval. It
passed the power to a second agent, and there the approval ends. The second agent passed it on to this one. So all of its authority was never
approved. And the logs never show it using the administrator power."

**Why it matters:** each hand-over looked harmless. Only the whole chain shows the problem.

### 3. Rehearse (60 seconds)
**Click:** Rehearse a breach, then the button of the same name on the next screen.

**Say:** "Suppose an attacker takes over this agent. On a copy of the company we calculate what the permissions would allow: the
customer ledger, the payment cards and two critical services, by four routes. This is a simulation. It does not say that a vulnerability exists."

### 4. Contain (75 seconds)
**Click:** Find the smallest safe fix. Then remove the tick at "Only fixes that help and break nothing" and scroll the list to "Disable
agent:ledger-sweeper".

**Say:** "The obvious answer is to switch it off. That removes everything, but it stops two pieces of regular work. TrustTrace
suggests taking away one permission, one step earlier, at the second agent. Exposure falls from 20 to 5 and no known work stops. One service stays
reachable, and the screen says so. A person decides. TrustTrace changes nothing."

### 5. Prove (45 seconds)
**Click:** Record this finding, then Open it in the Evidence Room. Click one evidence number, such as `ev-02185`.

**Say:** "Every statement leads back to a log record. What was seen, what was calculated and what was only simulated stand apart. Each
entry contains the hash of the one before it, so a later change is noticed."

**Last sentence:** "Most tools ask who has access. This one also asks who passed it on, whether anybody agreed, and what breaks if we take it away."

## If there is more time
| Minutes | Show | Point |
|---|---|---|
| 1 | Security Change Lab, "Assess several together" | Two harmless projects open a route to payroll, but only together |
| 1 | Research Lab | One of my four claims failed, and the screen says so |
| 1 | Download the finding as JSON, change one word inside `"finding"`, run `check-package` | The change is noticed without access to TrustTrace |

## Questions you should expect
**Is this real data?** No. A program invents the company and plants the problems. So the results say how well the method works there, not in a
real company.

**Is this new?** The parts are not. Attack-path tools, access graphs and tools for machine identities exist. What I test is the connection: where
authority came from, how it changed, and which fix stops the least work, with one chain of evidence. See [positioning](../research/positioning.md).

**Where does the 20 come from?** Four reachable targets, each with the highest value, 5. The values and weights are my own judgement, not an industry
standard. They are all in one file, `config.py`.

**Why not remove the last bit of exposure too?** The agent uses that permission regularly. Nobody approved it, so a person should decide: approve it
or replace it. The program does not know which is right.

**Could an attacker's activity look like regular work?** Yes, if the attacker is patient. That is a known limit.

**Does an AI model decide anything?** No. Fixed calculations decide, and the same input gives the same answer. The assistant only puts results
into words. Its sentences are checked for invented names, numbers and incidents, but not for wrong conclusions.

**What did not work?** The drift score. I expected it to warn earlier about slow changes. It warned about a week *later* than a very simple rule. See the
[research summary](../research/summary.md).

**Is it tamper-proof?** No. It makes changes visible. Somebody who can rewrite the whole ledger can also recalculate every hash, unless a copy of
the last hash is kept elsewhere.

**Can we try it on our systems?** Not yet. It has no HTTPS, no connection to real systems and no independent security test.

**How do you know that it is correct?** Tests, a second program that calculates the same reach independently, and deliberate mistakes put into the code to
see whether a test notices. Of 100 such mistakes in the newest part, 82 were noticed. The audits were done by the project itself, not by outsiders.

## Better not said
| Not this | But this |
|---|---|
| "The agent was hacked" | "If it were taken over, the permissions would allow this" |
| "It finds all hidden identities" | "It found those that were planted here" |
| "It works" | "On made-up companies, three of four claims were supported" |
| "Tamper-proof" | "Changes become visible" |

## If something fails
- **The website does not open:** run `docker compose -f ..\compose.yaml ps` in the `backend` folder. Every service except `setup` should say "healthy" or "Up".
- **No time to repair it:** `.venv\Scripts\python -m trusttrace.demo` shows the same five steps in the terminal, without Docker and without a login.
- **Nothing works:** use the pictures. The story is the same.
