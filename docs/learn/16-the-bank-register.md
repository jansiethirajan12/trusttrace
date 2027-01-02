# Lesson 16: A bank that knows what it has

**Files:** `backend/trusttrace/governance/`, `frontend/src/components/register/`, [enterprise register](../architecture/enterprise-register.md)

## 1. Ten lists are not a register
A bank could keep ten spreadsheets: people, applications, risks, controls and so on. Each could be perfect, and still nobody could answer: *which
service for customers depends on a control that nobody has tested?* The answer lies between the lists.

So the connections are records too. Each reads as a sentence: "Payments Hub supports Customer payments".

Open **Enterprise Register**, choose *Customer Assist agent*, and click *Customer payments* under "this could be affected". A chat assistant reaches
payments in two steps. That is not an attack. It is a reason to look.

## 2. Let the database say no
Python checks every input. But somebody can forget a check, or write to the database directly. Therefore the allowed connections are stored in a small
table, and each connection must point to one of its rows (a **foreign key**). "An application reduces a risk" has no such row, so it cannot be stored.

Python explains, the database guarantees.

## 3. Not proven is not broken
There is no accepted evidence for *Privileged access review*. Does the control fail? Nobody knows. TrustTrace calls that **missing** and
says what would settle it. Writing "failed" would be as invented as writing "works".

## 4. Dates that nobody has to remember
An exception was allowed until 15 November. No program changes its status at midnight. The status is calculated whenever somebody looks. A stored
"active" would go on being wrong until somebody noticed.

## 5. Two people, one record
Ana and Ben open the same record, both as version 1. Ana saves, and it becomes version 2. Ben saves his change "based on version 1" and is refused.
Without the number, he would undo Ana's work without knowing it. This is called **optimistic locking**: nobody has to wait, but everybody is checked.

## 6. The race at the login
The limit was five wrong passwords. Twenty sent *at the same moment* all got an answer, because each one counted the failures before any other had
been written down. Now the counting happens again, one after the other, before an answer is given.

Rule to remember: **check and act must be one step**, or something fits in between.

## 7. In React
`RegisterScreen` keeps the open record in the address (`?record=...`), not in a variable. So the back button works, and a link can be shared. The forms
are not written by hand for each kind: the server describes the fields, and one component draws them.

## Try this
1. Register a risk of your own, connect it to an application, and watch its open questions disappear one by one.
2. Open the same record in two browser windows and change it in both. What does the second one say?
3. In `bank.py`, give `app:customer-assist` a technical owner, and run `pytest tests/test_governance_bank.py`. Which test notices?

## Check yourself
1. Why can "expired" not be found in any table?
2. Why does the form not let you type in who approved an exception?
3. A register raises no questions at all. Is the bank safe?

## Limits
- A register knows only what somebody wrote into it.
- It decides nothing. Access, risks and controls have their own screens for that: lessons 17 to 19.
