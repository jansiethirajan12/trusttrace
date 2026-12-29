# Lesson 14: Two harmless plans, one dangerous company

The last part of the audit: the change lab, the evidence, the assistant and the Research Lab. Four things from the project brief were still
missing, and seven mistakes were found.

**Files:** `engine/together.py`, `assistant/check.py`, `ledger/package.py`, `research/experiments.py`, `experiment_run.py`,
`api/experiments.py`, `tests/audit/test_change_and_proof.py`

## 1. Harmless + harmless = dangerous
| Project | Alone |
|---|---|
| A pipeline gets admin on the message gateway, to delete old messages | Ready: nothing sensitive is behind the gateway |
| Payslip messages: a new account may read payroll, and its password is stored in the message gateway | Ready: nobody administers the gateway |

Now let both go live. The pipeline administers the gateway, the gateway holds the password, and the password opens payroll.

No review of a single project can see this, however careful it is. So `assess_together` applies all plans to **one** copy, and keeps what no
single assessment showed. Then it leaves out each project in turn: if the problem disappears, that project was needed.

## 2. A sum that hid something
One plan took away a dangerous permission and gave another one just as dangerous. Difference: zero. So it looked harmless (P3-006).

A difference of zero can mean "nothing happened" or "two things happened". Now what was gained and what was lost are counted apart.

## 3. The harmless half of a sentence
The checker wanted to see "could" in a sentence about a simulation. So this passed:

> The agent was compromised. An attacker could reach the card data.

"Could" was there, only in the wrong half (P3-001). Now every part has to be right by itself. The same trick had worked in suggestions, in
guesses, with numbers written as words, and with a Cyrillic "а" that looks exactly like an "a".

## 4. A receipt for something missing
An evidence package holds the finding and the records it cites. If a record could not be found when it was exported, the package says so. That
honest list was also a hiding place: remove a record, write "not found", and the check was satisfied (P3-004). But the finding holds a hash of
every record that existed. **A hash without its record now means: somebody removed it.**

## 5. An experiment with one changed thing
In the Research Lab you can take records away and see what happens. The same made-up companies are measured twice, with the same alert lines, and only the missing records differ. So the difference must come from them. That is what "controlled" means.

It runs in a second process. Whoever measures must know the right answers, and whoever searches must not, so the two are kept apart. A second
process can also be stopped when it takes too long.

## Try this
1. In the Change Lab, choose "Assess several together". Remove one tick at a time. When does the red route disappear?
2. In the Research Lab, run three companies without 40% of the approvals. Then download the report and repeat it in the terminal.
3. Export a package as JSON, delete one source record in a text editor, and run `python -m trusttrace.manage check-package FILE`.

## Check yourself
1. Why is it not enough to assess every project alone, even if every assessment is right?
2. Why can finished experiments not be deleted?
3. Someone changes both the finding and its hash in a package. What would still give it away?

## Limits
- Only stored projects can be combined, not one that you type in.
- If several combinations lead to the same problem, leaving out a single project does not help. The screen says so, but does not list them.
- Five companies are few. A small experiment shows a direction, no more.
