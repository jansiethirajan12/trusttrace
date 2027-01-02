# Access governance

It answers four questions about Halden Bank, which is fictional: who can do what, who agreed to it, is it still needed, and what has to change when
somebody joins, moves or leaves? Nothing here reaches a real system. All limits, roles and rules are examples, not a standard and not taken from a real bank.

## The parts

| Part | Meaning |
|---|---|
| Permission | One thing that can be done in one application, such as "Release a payment". It may be **far-reaching** (it can bypass the normal way of working) and may be half of a pair of **duties** |
| Role | What a job needs: for which department, for which types of identity, who owns it, what it includes, and what may be asked for on top for a limited time |
| Access | One identity holds one role or one permission: standing, temporary or emergency, from a day, until a day |
| Passed on | One identity lets another one use a permission, for example a person an AI agent |
| Request | Somebody asks, others decide. Decisions can only be added, never changed |
| Review | A round in which every listed access is confirmed or removed |
| Conflict | Two duties that must not be in one hand, and why |

Code: `backend/trusttrace/governance/access/`. `model.py` holds the words and limits, `rules.py` and `lifecycle.py` the thinking (no database),
`store.py` the steps, `tables.py` the tables.

## Who decides

1. The **owner** of the role or application always decides.
2. A **second person** from Information Security or Technology Risk decides too, if the access is far-reaching, or if it puts two separate duties in
   one hand. What was passed on counts.

Nobody decides about their own access or their own request, and one person takes only one step. These rules are checks of the database as well.
Which steps are needed is worked out again at each decision, because access may have changed since somebody asked.

Emergency access starts at once, ends after a day, and the same people judge it afterwards. Until they do, it stays an open question.

## Joining, moving, leaving

`plan_change` compares what somebody has with what the new job needs, and sorts it into: ends at once, can stay, needs an approval first. Each line has
its reason. The plan carries a **seal**, a short hash of its content. Carrying it out sends the seal back, and the server makes the plan again: if
anything has changed, nothing happens.

Old access ends at once, and new access only becomes a request. So for a while the person may be able to do nothing. That is deliberate: the other order
would leave both jobs in one hand.

## Decisions

| Decision | Why | Price |
|---|---|---|
| What somebody can do comes from the same engine as Authority DNA | Rights passed on to an agent count, and there is one definition of authority | Each answer is calculated from all access of the organisation |
| Expiry is a date, not a job that runs at night | Nothing can be forgotten or fail to run | The answer depends on the day |
| What was passed on ends for good when the giver loses it | Otherwise it would silently return with the giver's next access | It has to be agreed again. The screen can take back what was passed on, but cannot pass on permissions yet |
| The connection "can use" in the register follows the access | Two lists that say different things are worse than one | "Can use" that somebody enters by hand without access becomes an open question |
| The department of a person changes only through a move | Otherwise a change of text would skip the look at the access | The register refuses it and says where to go |
| In the fictional bank one login may play everybody | One visitor can try both sides of an approval | It shows the process, not protection. The history keeps the login and the person |
| In any other organisation a login is one named person | Separate duties mean nothing if one login can be everybody | Somebody has to connect logins with people: `manage add-member` |
| A foreign organisation is answered like one that does not exist | Even the name of a client can be confidential | Somebody who mistypes a name gets no hint |
| Logging out ends every login of the account | A copied token must become worthless | Other devices have to log in again |

## Limits

- **Every analyst may still change owners and line managers in the register.** Whoever does that changes who may decide. The history shows it, but
  nothing prevents it: gap G-IAM-05.
- A use is a date in the records. It does not come from real logs.
- An unused or unconfirmed access is a reason to ask, not proof that it is wrong.
- Conflicts are pairs of duties inside one organisation. Two people who work together are not found.
- Nobody is reminded of anything. Open questions appear when somebody looks.
