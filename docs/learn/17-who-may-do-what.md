# Lesson 17: Who may do what, and who agreed

**Files:** `backend/trusttrace/governance/access/`, `frontend/src/components/access/`, [access governance](../architecture/access-governance.md)

## 1. Two halves of a payment
At Halden Bank nobody may create *and* release a payment. Priya creates, Katya releases. Good.

Then Priya lets an AI agent create payments for a test. Three weeks later Katya lets the same agent release small refunds. Each of them gave away only
what they had. Neither knew of the other. Now the agent can invent a payment and send it off.

Looking at each person, everything is fine. The problem exists only when you follow what was **passed on**. Open **Access Governance**, then *Customer
Assist agent*, and see both routes. This is called **segregation of duties**, and the function is `duties_in_one_hand` in `rules.py`.

## 2. Moving is harder than joining
Somebody who joins needs access and complains until it is there. Somebody who moves *keeps* the old access, and nobody complains. After three jobs,
one person can do three jobs' worth of damage.

Open *Priya Nair* and plan her move to Platform operations. Everything from Payments ends at once. The new role is only *asked for*.

## 3. The seal on the plan
You read a plan, think about it, and click ten minutes later. What if the records changed in between? Then you would agree to something you never saw.

So the plan is turned into a short fingerprint, the **seal**. The click sends the seal back. The server makes the plan again and compares. Different
seal: nothing happens, read again. You met the idea in lesson 16 as the version number. Here it protects a whole calculation instead of one record.

## 4. Who may say yes
Not the person who asked, and not the one who gets the access. Python checks it. The database checks it as well: a decision repeats the names from
the request, a foreign key keeps them equal, and `CHECK (person <> identity)` does the rest. Even a mistake in the Python code cannot store a self-approval.

## 5. The emergency door
At three in the morning nobody is there to approve. A system without an emergency door gets a secret one. So there is an official one: it opens at
once, closes after a day, and others judge afterwards. If nobody judges, it stays on the list of open questions.

## 6. A test found a real mistake
A joiner with an unsuitable role must be refused, and nothing may remain. A test found half a record in SQLite. The reason: a **savepoint**
(a bookmark inside a transaction) was set before any transaction had begun, so closing it stored the data for good. PostgreSQL was not affected.
The fix is four lines in `db/engine.py`.

Rule to remember: **test what must not remain, not only what must be refused.**

## 7. In React
Many small components need to know as whom you act. Handing it through every layer would be tiring, so `DeskProvider` puts it in a **context**: any
component below can ask for it with `useDesk()`. The login in `account.tsx` works the same way.

## Try this
1. Approve Henrik's waiting request as Henrik. What does the server say? Then do it as Katya and as Jonas.
2. Let Katya leave the bank (only the plan). What can the agent no longer do?
3. In `bank.py` of the access folder, remove the conflict `create-and-release`, and run `pytest tests/test_access_bank.py`. Which tests notice?

## Check yourself
1. Why does old access end *before* the new one is approved?
2. Temporary access ends, but no program runs at midnight. How?
3. Priya gets her old job back. Can the agent create payments again?
