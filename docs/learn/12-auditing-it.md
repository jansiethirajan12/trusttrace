# Lesson 12: Auditing your own work

Before this step, 562 tests passed. Then we looked for mistakes on purpose, and found them in the core that everything rests on.
This lesson is about *how* they were found, because that is what you can reuse.

## 1. Why did the old tests miss them?
Most tests used the fictional company. The company and the program were written by the same project, so they share habits. In our
company, for example, a permission that had ended was never used before it ended. So nobody noticed that such a permission
*came back to life* (finding P1-001).

`tests/audit/worlds.py` builds tiny companies by hand instead: one grant, one delegation, one log line. You can work out the right
answer on paper, and compare.

## 2. Four ways to look
| Way | Idea | File |
|---|---|---|
| Hand-made cases | Work out the answer on paper, on both sides of each limit | `tests/audit/test_units.py` |
| Property-based | Write a rule that must *always* hold; a tool invents hundreds of companies and looks for one that breaks it | `tests/audit/test_properties.py` |
| Attacks | Send what no honest person would send | `tests/audit/test_security.py` |
| Mutation | Break the program on purpose. If no test fails, a test is missing | `tests/audit/mutate.py` |

A property looks like this: *"taking something away never gives anybody more power"*. You do not need to know the answer for each
company, only the rule. When it fails, the tool shrinks the example until only the essential part is left.

The strongest property compares two programs. `can()` in that file calculates permissions in the most simple-minded way: start at the
holder, try every route upwards. The engine works the other way round. If both agree on hundreds of random companies, a shared mistake
is still possible, but much less likely.

## 3. Fixing it properly
Every defect got a number, and a test **before** the fix. The test must fail first. Otherwise you do not know that it tests the
defect at all. Those tests stay forever, in `test_regressions.py`.

## 4. Five things that sound like one
| | Example |
|---|---|
| Identity | `agent:query-runner`, which stays the same for years |
| Running copy | `run:query-runner-07`, which started on Tuesday |
| Credential | `cred:insight-lead`: the key it showed |
| Mandate | "may read the analytics lake", from its parent |
| Effective permission | what comes out when you add everything up |

In our company, query-runner acts with a key that belongs to somebody else. If you treat identity and credential as one thing, you
blame the wrong agent.

## 5. Protecting the evidence
The ledger always protected *conclusions*. But the log lines below them could be changed without anybody noticing. Now each stored
company has a hash of all its records, and each finding stores the hash of every record it cites. If something differs, TrustTrace
refuses to answer. That is annoying, and right: a wrong answer that looks sound is worse than none.

## Try this
1. In `engine/authority.py`, change `d.scope & parent.keys()` to `d.scope`, and run `tests/audit/test_properties.py`. Read the
   smallest example it finds. Change it back.
2. Open Investigations, choose "circular trust", and explain in one sentence why nobody can say who gave that authority first.
3. Run `python tests/audit/mutate.py 20 5`. Is there a change that no test noticed? Does it matter?

## Check yourself
1. Why must a regression test fail before the fix?
2. All planted problems were found. Why does that not mean that TrustTrace finds all problems?
3. What can a hash per company not detect?

## Limits
- We audited ourselves. An outsider would ask questions that we did not think of.
- Mutation testing covers the core, on a sample.
- Nothing here is a penetration test.
