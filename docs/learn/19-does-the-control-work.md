# Lesson 19: Does the control work, and how do we know

**Files:** `backend/trusttrace/governance/controls/`, `frontend/src/components/controls/`, [control assurance](../architecture/control-assurance.md)

## 1. Two questions about a smoke detector
Is a smoke detector the right thing against fire in the kitchen? That is the **design**. Does yours have a battery? That is the **operation**.

A good detector without a battery protects nobody. A working one in the garden does not either. So both answers are needed, and one cannot replace
the other. Open **Control Assurance**: the list has a column for each, and no column that mixes them.

## 2. "We don't know" has several forms
Open *Privileged access review*. 22 accounts should be reviewed each quarter. 14 have a signed decision. About 8 there is nothing.

Did the control fail? Nobody knows. Did it work? Nobody knows that either. So the app says "not concluded: the evidence is incomplete", and that
Jonas has to provide the missing part. Compare it with *Proofreading of account statements*: in October the letters were sent before anybody had
checked them. That is a shown failure, and it is worded differently.

## 3. Nobody can type "effective"
Look at `ControlTest` in `model.py`. It has answers and numbers, but no conclusion. `judge_operation()` in `rules.py` works it out, each time
somebody looks.

Why not store it? Because it would become wrong in silence. Evidence counts until a day. On the day after, the same test gives another answer,
without anybody changing anything. A stored "effective" would still be there.

The order of the `if`s matters. A failure is checked first. If missing evidence came first, somebody could hide a failure by withdrawing the paper.

## 4. Four eyes, three times
The owner does not test their own control. The tester does not confirm the test. Whoever hands in evidence does not accept it. Python checks this
with a clear sentence, and the database has a rule as well (`CHECK (decided_by <> person)`), in case one day some other code forgets to ask.

## 5. A file from somebody else
An upload is the most dangerous thing a website can accept. Look at `files.py`. It is short, because almost everything is forbidden:

- Few kinds of files, and the **content** is checked, not only the name. Every PDF starts with `%PDF-`.
- The name never becomes a path. `../../etc/passwd` is refused.
- The app never shows the file. It only offers it as a download, so a script inside it cannot run on our page.
- A size limit, before the file is even read.

## 6. "I fixed it" closes nothing
Jonas says that the problem is solved. The issue then *waits for validation*. Only a later test, about the time after the repair, can close it, and
Jonas cannot do that himself. If the new test fails, the issue goes back to him.

## 7. In React
Forms here send JSON, and a file is not text. `FileReader` turns it into **base64**: every three bytes become four letters. That makes it a third
larger, which is why 600 kB is the limit although a request may have 1 MB.

## Try this
1. Act as Jonas, hand in a file for the access review, and try to accept it. Then act as Amara.
2. The evidence is accepted now. Why does the page still say "incomplete"?
3. In `rules.py`, move the check for a failure below the check for evidence, and run `pytest tests/test_control_rules.py`. Which test notices?

## Check yourself
1. All five questions about the design are answered with yes. Why may a risk still not be rated lower?
2. A control was tested with one of 31 cases gone wrong. What does the app say, and why not "failed"?
3. What does a fingerprint of a file show, and what does it not show?
