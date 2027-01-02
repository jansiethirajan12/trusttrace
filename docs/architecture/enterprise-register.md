# Enterprise register

The register answers four questions about an organisation: what is there, who is responsible, what depends on what, and what does nobody know?
Its example is **Halden Bank**, which is fictional. All lists, scales and rules are examples, not a standard and not taken from a real bank.

## The records

Ten kinds: identity, application, business service, third party, project, risk, control, evidence, issue, exception.

```
third party ─provides─> application ─supports─> business service
                          ^      ^                     ^
identity ──────uses───────┘      │                     │
project ──────changes────────────┘                     │
evidence ─shows─> control ─mitigates─> risk ──affects──┘
                    ^                   ^
issue ──concerns────┘                   │
exception ─────────leaves open──────────┘
```

The drawing shows the main connections. All 25 are in `RELATIONS` in `backend/trusttrace/governance/model.py`. Tables, input checks, forms and
sentences on the screen are made from that file.

## Decisions

| Decision | Why | Price |
|---|---|---|
| A new package beside the trust engines, with its own fictional organisation | The research rests on Halden Freight, which must stay exactly as it was | Two fictional organisations until later phases run the engines on the bank |
| Records can change, and every change goes into an append-only history | Governance is a process. Whole snapshots, as used for Halden Freight, know no single change | The history is protected by database triggers, not by hashes. An administrator of the database could remove a trigger |
| One table per kind, and one table for all connections | Each kind has its own required fields; connections can be followed in one way | The database checks fields and connections, Python explains a refusal |
| Allowed connections are rows in a table, and a foreign key points to them | A connection that makes no sense is refused even if Python is bypassed | A new kind of connection needs a migration |
| The organisation is part of every key | A connection between two organisations cannot be stored | Longer keys |
| "Expired" and "overdue" are calculated from dates, never stored | A stored status would be wrong from the day somebody forgets to change it | The answer depends on the day, so each organisation has one |
| Halden Bank lives on 1 December 2026 | Its story would otherwise change every day | New entries carry two dates: the day of the story, and the real time in the history |
| Status, approval and review results cannot be typed in | They must come from a process with two people. For identities, risks, controls and evidence it exists: [access governance](access-governance.md), [technology risk](technology-risk.md), [control assurance](control-assurance.md) | For other kinds, the screen can show them but not change them yet |
| A change names the version it is based on | Two people cannot overwrite each other without noticing | The second one has to look again |
| Missing evidence is a question, not a failure | Nobody knows whether the control works | A reader has to understand the difference, so every question says it |
| A guess stays a guess | A route is only as certain as its weakest connection. A known route is preferred, even if it is longer | Some routes look longer than necessary |

## Open questions

Fifteen rules in `questions.py` look for what is missing, overdue or contradictory. Each answer says what was found, why it matters and what to do
next. They judge the records, not the bank: a perfect register of a badly run bank would raise no question.

## What follows from what

`trace.py` follows connections in the direction in which trouble would travel, and shows each step as a sentence. It shows what **could** be
affected. It does not say how likely that is, or that anything has happened. What nobody recorded does not appear.

## Not built yet

Project approvals, and the processes that change the status of applications, projects, suppliers, exceptions, and of issues that are not about a
control. See the
[roadmap](../audits/remediation-roadmap.md).
