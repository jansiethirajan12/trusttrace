# Lesson 11: From a program to a system

**Files:** `engine/snapshots.py`, `ledger/package.py`, `ledger/pdf.py`, `policy/opa.py`, `policies/gates.rego`, `observe.py`,
`tracing.py`, `compose.yaml` (the Python files are in `backend/trusttrace/`)

## The problem
Everything worked on my computer, for me, on a good day. Five questions were still open. What did the records say *before* somebody
corrected them? How do I convince a person who has no login? Who may change the rules? What happens on a bad day? How does somebody
else start all this?

## 1. Two stored states
The map can already show an earlier date. But it does so with *today's* records. If somebody deletes a permission from the
registry, it vanishes from every date. Only a stored snapshot still has it. So `compare_states` takes two complete snapshots and
answers three questions: what appeared, what disappeared, and who gained power, approved or not.

`seed --as-of 2026-09-01` stores what was on record that day. Compare it with today, and the forgotten agent appears out of nowhere
with three permissions that nobody approved.

## 2. The investigation package
A finding cites records such as `ev-02181`. Without a login, that is just a number. The package therefore contains the finding, every
record it cites, and the state of the ledger. There are two formats: **PDF** for people, **JSON** for programs.

`python -m trusttrace.manage check-package FILE` calculates the hash again, without any database. Note what the hash covers: the
finding, not the attached records. The package says so itself, because a seal that promises too much is worse than none.

One detail in `pdf.py`: all text is *escaped*. A name in a log is chosen by whoever created the account. Without escaping, a
name like `<img src=...>` would become part of the document's layout.

## 3. Rules outside the program
| Part | Its job |
|---|---|
| Engine | Finds facts: "svc:x gets admin on app:y, and nobody approved it" |
| Policy | Judges them: "then the approval gate fails" |

**OPA** (Open Policy Agent) is a small server that answers questions with rules from a file. The rules are written in the language
Rego. A security team can change `policies/gates.rego` and test it, without touching Python.

What if OPA does not answer? Then there is **no verdict**. It would be easy to use the built-in rules instead, but then nobody would
notice that the stricter policy was skipped. This is called *failing closed*. And because rules change, every recorded
assessment names the policy that judged it, by its hash.

## 4. A bad day
- **Log:** one line per request, as JSON, so a program can search it. It contains `/identities/{id}`, not the name that was asked for.
- **Reference:** an unexpected error shows the visitor only a code such as `6f0b5d3c6c1d`. The administrator finds the same code in
  the log, next to the full story, and under `GET /status`.
- **Trace:** a tree of steps with times. It answers "why did this take four seconds?". Off unless you name a collector.

While testing the traces, a test failed: names showed up in them. The cause was not our code. FastAPI had started to record its own
traces, with full addresses. Without that test we would have leaked names while believing we did not.

## 5. Containers
A **container** is a program packed with everything it needs. `compose.yaml` lists ours and their order: the database must be healthy
before `setup` creates the tables, and `setup` must finish before the API starts. The containers run without administrator rights and
cannot change their own files.

## Try this
1. In `policies/gates.rego`, add this line to `documents`: `"owner": "ownership"`. Then run the policy tests (the command is at
   the top of that file) and `tests/test_policy.py` with a policy server. Which one notices, and why is that good? Change it back.
2. Export a finding as JSON, change one word inside `"finding"`, and run `check-package`.
3. Stop the policy server (`docker compose stop opa`) and open the Change Lab. What still works, and what does not?

## Check yourself
1. Why can the date field on the map not replace stored snapshots?
2. Why is "no verdict" better than the built-in verdict when OPA is down?
3. Someone changes a finding *and* recalculates its hash. What still exposes them?

## Limits
- Nothing sends an alert. Somebody must read the log or `/status`, whose counters start again at zero after a restart.
- There is still no HTTPS, so everything stays on one computer.
- After changing a policy file, restart the policy server: `docker compose restart opa`.
- The policy decides about facts that Python selected. A rule about something the engine does not report needs Python after all.
- The website itself writes no structured log.
