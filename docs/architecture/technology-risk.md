# Technology risk

It answers four questions about Halden Bank, which is fictional: what could go wrong, how bad would it be, what is shown to help, and who decided what
to do? The method is an example. It is not a standard, not taken from a real bank, and its numbers are judgement calls.

## The parts

| Part | Meaning |
|---|---|
| Risk | A record of the register: because of a cause, something could happen, which would mean a consequence. It has an owner, a category and connections |
| Method | Scales, matrix, limits, who may accept what, and after how many days somebody is asked again. Each change is a new version |
| Assessment | What one person judged, with reasons, and what the method calculated. It counts after a second person has confirmed it |
| Treatment | The decision: reduce, avoid, transfer or accept. It is proposed by one person and agreed by another |
| Action | One piece of work of a treatment, with a name and a date |

Code: `backend/trusttrace/governance/risk/`. `method.py` holds the calculation, `rules.py` who may do what and what does not fit (both without a
database), `store.py` the steps, `tables.py` the tables.

## From judgement to rating

People judge, and the method only calculates. Both are kept and shown apart.

1. People judge the likelihood and the impact for customers, money, law and operations, as if there were no controls. The highest impact counts.
2. The matrix turns both into the **inherent** rating.
3. People conclude what each control in operation does. Working as intended lowers by two levels, working with gaps by one. A preventive control
   lowers
   the likelihood, a detective or corrective one the impact. On each side only the strongest counts, unless the method says that they add up.
4. The matrix gives the **residual** rating.

Each step is a sentence on the screen, so the rating can be worked out again by hand.

**A control lowers nothing if it is only planned, if it failed, or if nobody has shown that it works.** "Works" can be chosen only if the register
holds evidence for the control that was accepted and still counts. "Failed" and "not shown" lead to the same number, but they are different answers
and
are worded differently.

## When a rating is out of date

The confirmed rating is never changed by the system. The screen shows it, why somebody has to look again, and what the same judgements would give
today. The reasons are: another version of the method, evidence that no longer counts, a control that was added or is gone, another category, or too
much time.
If the scales themselves have changed, nothing is calculated, because "3 of 5" may now mean something else.

## Who decides

| Step | Who |
|---|---|
| Confirm a rating | The risk owner, Information Security or Technology Risk, but not the person who made it |
| Agree to reduce, avoid or transfer | The same people, but not the person who proposed it |
| Accept | Depends on the rating. In the example: low also by the owner, moderate and high only by Technology Risk, critical by nobody |
| Say that work is done | The person named for it, the risk owner, Information Security or Technology Risk |
| Close | Information Security or Technology Risk, but nobody who owns the risk, rated it or worked on it |
| Change the method | An administrator, with a reason |

## Decisions

| Decision | Why | Price |
|---|---|---|
| A rating keeps the version of the method that it used | A new method must not rewrite what people once agreed to | After each change all risks have to be assessed again |
| An acceptance has an end and never renews itself | Silence is not a decision | Somebody has to decide again |
| An accepted risk keeps its full rating everywhere | Accepted is not solved | The list looks worse, and that is honest |
| Finished work does not lower a risk. Only a new, confirmed rating does | "We did something" is not "it helped" | One more step |
| The old plan applies until a new one is agreed | Otherwise a proposal would be enough to get rid of an unwelcome decision | |
| An acceptance ends if the risk turns out to be bigger | The person agreed to something smaller | |
| A closed risk opens again with a new confirmed rating | Nothing is solved for ever | |
| The suggestions come from rules and change nothing | No language model takes part in a rating | They are simple |
| A rating that a method no longer knows counts as the worst | Nothing should look harmless by accident | |

## Limits

- **The app cannot review evidence yet.** Control tests and the acceptance of evidence come in Phase 4 (G-BMC-02, G-BMC-03). Until then a control
  can only
  count because of evidence that the fictional scenario brought along. A risk can become smaller through a changed likelihood or impact, with a
  reason.
- Nobody checks whether a judgement is sensible. The second person is the only protection.
- A matrix is coarse. It puts quite different risks into one box, and two moderate risks are not added up to a high one.
- The names of the ratings, the areas, and a few other parts of the method can be changed through the API only.
- Every analyst may still change who owns a risk, and so who may confirm: gap G-IAM-05.
- Nobody gets a message. "Escalate" is a sentence that appears when somebody looks.
- In the fictional bank one login can play everybody. In any other organisation a login is one person.
