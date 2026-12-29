# Lesson 7: The Security Change Lab

**Files:** `synth/projects.py`, `engine/change.py`, `engine/gates.py`, `engine/safer.py`, `engine/assessment.py`,
`api/changes.py`, `changes.py`

The earlier lessons find problems that already exist. This one asks: "what problem are we about to create?"

From the `backend` folder:

```powershell
.venv\Scripts\python -m trusttrace.changes
.venv\Scripts\python -m trusttrace.changes --project prj-cloud-settlement
```

## What happens
1. **Check the plan.** Does everything it names exist? If not, stop.
2. **Build a copy** of the company in which the plan is already live.
3. **Rehearse a breach in both** and keep only the differences.
4. **Apply the gates:** eight yes-or-no rules, each with its reason.
5. **Look for a safer version** that still does the job.

Almost no new security logic was needed. Rehearsal, authority and approvals are the same code as before, run twice.

## The most important result
The migration stores the cloud vendor's password in the secrets hub. On its own, that is good practice.

But `ci:build-08` can already administer the secrets hub, and nobody approved that. So an old problem plus a sensible plan
gives `ci:build-08` a new route to the daily settlement: exposure 15 -> 23.

Someone reviewing only the plan would miss it. Someone reviewing only today's permissions would miss it too. It exists only
in the combination.

## The gates
| Gate | Decided by |
|---|---|
| ownership, approval, existing-reach, vendor, continuity | Facts. Failing one means **not ready** |
| powerful-access, data-protection, fallback, vendor review | Documents. A missing one means **evidence needed** |

A document can never cancel out a fact. `test_paperwork_never_outweighs_facts` hands in every possible document for the two
dangerous projects, and they still fail.

There is no overall score, on purpose. "72 out of 100" can be argued with; "this account has no owner" cannot.

## The safer version
Each risky part gets one alternative, such as leaving out an unapproved permission or handing over less. An alternative is
kept only if it makes something better, makes **nothing** worse, and all planned work stays possible.

- **Refund assistant:** one change (hand over one permission instead of everything) makes it ready.
- **Cloud migration:** three changes cut the added exposure from 48 to 17. It is *still* not ready, because nobody owns the
  copy job and a vendor can reach the settlement. Those are decisions for a person, so the tool says so and stops.

Each project is judged alone. Lesson 14 shows two harmless projects that are dangerous together.

## Two traps
- **Future dates.** Planned permissions start in the future. Compared literally, they would not be active yet and every plan
  would look harmless. So the copy treats the plan as live today.
- **Typing mistakes.** A permission for `app:paymets-core` matches nothing and would look perfectly safe. So an unknown name
  is an error, never a pass.

## Why it is fast
Your position changes only if you can reach the start of an arrow that was added or removed. Everyone else is skipped.
`test_shortcut_gives_the_same_answer_as_checking_everybody` compares this with the slow way, on random changes too.

## What this cannot do
- It assesses only what the plan mentions. A forgotten detail stays invisible.
- For documents, it sees that one was named, not whether it is any good.
- In a plan you type in yourself, approvals are your own claim. Nobody checks that the approver really agreed.
- The seven projects and their answer key were written by the same hand as the engine. All verdicts match, but that shows the
  rules work as designed, not that they are the right rules for a real company.
- Added exposure is summed over all identities. It is good for comparing versions of one plan, not for comparing companies.
- The gates exist twice: in Python, and as an OPA policy that can change without a new release. See lesson 11.

## Try it
In `synth/projects.py`, give the migration's copy job an owner (`d.node(sync, "cloud_workload", MARA, ...)`). Which gate
changes, and why is the verdict still "not ready"? Change it back after.

## Can you explain it?
Why must the safer version prove that the planned work is still possible? What would the search suggest otherwise?
