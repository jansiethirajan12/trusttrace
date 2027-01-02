# Control assurance

It answers three questions about the controls of Halden Bank, which is fictional: is it the right control, does it really work, and what shows that?
The sample sizes, the tolerance and the five questions are examples. They are not a standard and not taken from a real bank.

## The parts

| Part | Meaning |
|---|---|
| Control | A record of the register: what it should achieve, how often, who answers for it, which risks it reduces, what would show that it works |
| Test of the design | Five questions, each answered with yes, no or unknown, and a reason |
| Test of the operation | A period, how many cases there were, and how many of those looked at were as intended, went wrong, or had no proof |
| Evidence | Is asked for, handed in, reviewed, and stops counting on a day. Each submission stays on record |
| Issue | A deficiency with an owner and a date. It was raised from a test, or it stands in the register |

Code: `backend/trusttrace/governance/controls/`. `rules.py` holds the conclusions, who may do what and what does not fit (without a database),
`store.py` the steps, `files.py` the check of uploaded files, `tables.py` the tables.

## Two conclusions, never one

There is no field "effective". Both conclusions are calculated each time somebody looks, from the newest confirmed test and from the evidence as it
counts on that day.

| Operation | When |
|---|---|
| Works as intended | Enough cases, all as intended, with accepted evidence for the whole period |
| Works with gaps | The same, but up to 5% went wrong |
| Was shown not to work | More than 5% went wrong. No missing paper makes this disappear |
| Evidence is missing | Nothing was handed in |
| Evidence is incomplete | Some cases have no proof, or part of the period is not covered |
| Not tested enough | Too few cases, or people were only asked |
| Not verified | Nobody accepted the evidence, or it no longer counts |

The design has its own answers: designed well, not suited, unclear, out of date, or not assessed. It is out of date after two years, or as soon as the
purpose, the kind or the frequency of the control changes. An operating test counts for one year after its period.

**A risk may be rated lower because of a control only if both are shown.** Technology Risk asks for the same conclusions, so the two screens cannot
disagree. Ratings that rested on a control become out of date by themselves when its evidence expires.

## Who decides

| Step | Who |
|---|---|
| Test | Any active employee or contractor, but not the owner of the control |
| Confirm a test | Information Security or Technology Risk, but neither the tester nor the owner |
| Hand in evidence | Its owner |
| Accept, return or reject it | Information Security or Technology Risk, but not who handed it in, answers for it, or owns the control |
| Say that a deficiency was put right | The owner of the issue |
| Close the issue | Information Security or Technology Risk, but neither its owner, nor who repaired it, nor the owner of the control |
| Start or retire a control | Information Security or Technology Risk, but not its owner |

The database itself also refuses that somebody confirms their own test or accepts their own submission.

## Decisions

| Decision | Why | Price |
|---|---|---|
| People enter answers and numbers, never a conclusion | Nobody can simply type "effective" | The rules are simple, and a tester cannot argue with them |
| A case without proof is counted apart | It is neither a success nor a failure | One more number to enter |
| A shown failure comes first | Otherwise it could be hidden by withdrawing evidence | |
| A new test does not delete the old one | The past stays visible | |
| An issue closes only after a later test, about the time after the repair | Saying "repaired" shows nothing | Some issues stay open longer |
| A failed test after the repair sends the issue back | The repair did not hold | |
| What evidence says is locked once it was handed in | Otherwise its period could be stretched after the review | A mistake needs new evidence |
| Files are stored in the database | One backup, and no path that somebody could guess | 600 kB at most |

## Uploaded files

Only pdf, png, jpg, csv and txt are taken. The content must fit the name: a program called `report.pdf` is refused. Nothing is opened or shown by the
app. A file comes back only as a download, under a name that the app chose, with its fingerprint (SHA-256) on record. That shows whether the file
changed later. It does not show that its content is true.

## Limits

- **No virus scan.** In real use that is needed before anybody opens a file.
- The sample sizes, the tolerance and the five questions are constants in `controls/model.py`. They cannot be changed in the app.
- Whether the looked-at cases were chosen fairly is not checked. The tester says how it was done, and a second person agrees.
- The app checks dates and numbers of evidence, not its content.
- Only issues about a control have a process here. Other issues, and exceptions, come in Phase 7.
- Nobody gets a message. Overdue evidence appears when somebody looks.
- Everybody who can log in to this organisation can read the files.
- In the fictional bank one login can play everybody. In any other organisation a login is one person.
