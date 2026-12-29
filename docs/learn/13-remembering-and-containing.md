# Lesson 13: What was solved, and what must be closed together

Phase 1 checked the core. This step checks the other half: breach rehearsal, containment, trust drift and trust debt. Again the
tests were green before, and again there were mistakes.

**Files:** `engine/drift.py`, `history.py`, `debt.py`, `attack.py`, `remediation.py`, `tests/audit/test_response.py`,
`frontend/src/components/debt.tsx`, `rehearsal/assume.tsx`

## 1. A history that forgot
In the fictional company nobody had ever solved a problem. So nobody noticed that solving one *changed the past*: as soon as a
permission was taken away, the drift score of last month dropped to zero as well (P2-001).

The old question was "what is wrong **now**, and since when?". The new one is "what was wrong **on each day**?". That sounds slow.
But power can only change on days when a grant, a delegation or an approval begins or ends. So it is enough to look at those days.

The test does it the simple way and asks every half day. Both must agree.

The company now contains such a story: `ci:web-release` could deploy to payments for five weeks in the summer.

## 2. Two attackers, two answers
| The attacker has | Does a new password help? |
|---|---|
| one stolen credential | Yes, if it is that one |
| the whole identity, for example a hijacked agent | No, they simply receive the new one |

Before, TrustTrace only knew the second attacker, so replacing a credential always looked useless.

It also warns when somebody else works with the same credential: their work stops when you replace it.

## 3. The door that every route uses
Imagine a house with many corridors, but one door that you always pass. Lock it, and the corridors do not matter. In a graph this is
called a **dominator**. In the rehearsal of `agent:ledger-sweeper`, admin on payments-core is such a door for three of four targets.
The fourth is reached through the report store, and that is part of the agent's real work.

## 4. Two doors at once
Now imagine two doors to the same room. Locking either one achieves nothing. A search that asks "which *single* lock helps?" finds no
beginning and gives up, or closes the whole house (P2-008).

The answer: lock every door that nobody needs, then unlock one after the other for as long as the room stays safe. What remains is
necessary.

## 5. One strange log line
The attack map writes a position as `app:payments-core|admin`: the system, a bar, and what is held there. The code took such texts
apart at the bar. But the name of an action comes from a log, so somebody else chooses it. An action called `a|b` has a second bar, and
the whole rehearsal stopped (P2-009). An attacker could have switched it off with a single line.

Worse, the engine uses the words "control" and "disrupted" for itself. A log line with such an action looked like a takeover.

**The rule:** never mix your own signs with text from outside. Now signs in names are encoded, and the two words are reserved.

Random testing found it only in the last long run, after hundreds of tests had passed.

## 6. Solved debt is still a story
Trust debt grows by 5% a month, on top of the growth so far. That is compound interest, as at a bank. A solved problem stops costing
points on that day, but the curve keeps it.

The dashed part of the chart only continues the sum, with nothing fixed and nothing new. It is not a forecast.

## Try this
1. Open Trust Drift for `ci:web-release`. When did the score fall, and why not to zero on the same day?
2. Rehearse `agent:ledger-sweeper` with only its credential stolen. Compare the recommended fix with the one for full control.
3. Switch off "runtime takeover" and rehearse again. Which targets disappear? What would have to be true in reality for that?
4. In `engine/attack.py`, let `position` return `f"{resource}|{action}"`, and run `tests/audit/test_response.py -k p2_009`.
5. In `engine/remediation.py`, let `_only_together` return `None` at once, and run `tests/audit/test_response.py -k p2_008`.

## Check yourself
1. Why does it matter that the company contained no solved problem?
2. Why can a point that every route passes be better than a list of all routes?
3. Why can only a full rehearsal be recorded as evidence?

## Limits
- A reachable target is not a proven weakness. No attack was tried.
- "Harmless" means: breaks no work that is documented or visible in the logs. Yearly work may be missing from both.
- The weights of drift and debt are our own choice. Nobody has checked them against real incidents.
