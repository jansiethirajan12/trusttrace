# Lesson 18: How big is the risk, and who says so

**Files:** `backend/trusttrace/governance/risk/`, `frontend/src/components/risk/`, [technology risk](../architecture/technology-risk.md)

## 1. A finding is not a risk
In lesson 17 an AI agent could create *and* release payments. That is a **finding**: something you can look up. A **risk** is a sentence about the
future:
*because* the agent has more rights than it needs, a customer *could* talk it into a refund, *which would mean* money is gone.

Open **Technology Risk**, and then *AI agent can do more than it needs*. The finding is listed as the reason, and the risk has an owner.

## 2. Two numbers
**Inherent** is how big it would be without any protection. **Residual** is what is left with the protection that is *shown to work*.

Open *Privileged access is misused*. Without controls it is high, with them moderate. Two controls are connected, but only one lowers it. For the
other, the
evidence is incomplete, so nobody has shown whether it works. Hoping does not count.

Follow the six sentences under "What the method calculated" with your finger on the matrix. You should reach the same box.

## 3. People judge, the computer calculates
"How likely is it?" has no exact answer, so a person gives it, with a reason. "What do 3 and 4 give in the matrix?" has one, so the computer does
that.
Mixing both up would make a guess look like a measurement.

`rate()` in `method.py` is a **pure function**: no database, no clock, the same answer every time. That is why one test can compare it with a second,
differently written calculation over every combination.

## 4. Changing the rules without changing the past
The bank lowers its limit for data protection. Should old ratings change? No. People agreed to them under the old rules.

So a method is never edited. A new **version** is added, and each rating remembers its own. Open *Customer data reaches a third party*: it is still
moderate, it says why it is out of date, and it says what would come out today. That last part is only information, until a person confirms it.

## 5. Accepted is not solved
Sometimes living with a risk is the right decision. But it needs somebody who may decide it, and an end. *Messages to customers fail* was accepted
until 20 November. That
day is over, and nobody renewed it. It is as big as before, and now nobody answers for living with it.

## 6. Two people at the same moment
Amara clicks "confirm" and Henrik clicks "reject", at the same time. Each request first reads "still waiting", and both go on. This is a **race
condition**.

PostgreSQL has `SELECT ... FOR UPDATE` against this, but SQLite silently ignores it. The solution is `lock()` in `governance/store.py`: first write
something,
even if it changes nothing. Every database lets only one writer through. The other waits, reads again and sees that the decision was made.

## 7. In React
The form shows the calculation while you type. It would be easy to write the matrix a second time in TypeScript. Then there would be two
calculations, and one day they would differ. So the form asks the server (`/preview`), waits a moment after the last key, and ignores answers that
arrive too late.

## Try this
1. Act as Sofia and propose to accept the agent's risk. Who may agree, and for how long?
2. Take the agent's right to release payments back, and try to close the risk. What is still missing?
3. In `method.py`, set `"most"` to 1 and run `pytest tests/test_risk_method.py`. Which test notices?

## Check yourself
1. A control failed its test, another was never tested. Both lower nothing. Why are they still worded differently?
2. All work is done. Why is the risk not smaller?
3. Why may the owner of a risk not close it?
