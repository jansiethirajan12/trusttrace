# TrustTrace

[![checks](https://github.com/jansiethirajan12/trusttrace/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/jansiethirajan12/trusttrace/actions/workflows/checks.yml)

**Who holds power in a company's systems, who passed it on, and did anybody agree?** TrustTrace finds identities nobody registered, explains
how they got their authority, rehearses what an attacker could do with them, and suggests the smallest fix that stops no known work. Every
conclusion leads back to a record.

It is a research prototype on fully fictional data. It recommends; it never changes a real system.

![Map of the fictional company, with the identities furthest from what was approved](docs/demo/pictures/0-overview.png)

## The demo: a forgotten AI agent

| Step | What it shows |
|---|---|
| **1. Discover** | The agent `ledger-sweeper` acted 150 times in the logs. No registry knows it, and it has no owner. |
| **2. Investigate** | It is an administrator of the payment system. The power came through two other agents, and the approval ended on the way. |
| **3. Rehearse** | If it were taken over, its permissions would lead to card data, the customer ledger and two critical services. |
| **4. Contain** | Switching it off stops two pieces of regular work. Revoking one permission one step earlier removes 75% of the exposure and stops none. |
| **5. Prove** | The finding goes into a ledger. Each entry holds the hash of the one before it, so later changes are noticed. |

**Where the approval ended** (step 2)

![Authority DNA: the administrator permission came from a person through two agents, and the approval ends at the second one](docs/demo/pictures/2-investigate.png)

**The smallest safe fix** (step 4)

![Containment: exposure falls from 20 to 5, and no legitimate work stops](docs/demo/pictures/4-contain.png)

Script for showing it in five minutes, with likely questions: [docs/demo](docs/demo/README.md).

## Try it

**In the terminal**, with Python 3.12 (Windows):

```powershell
git clone https://github.com/jansiethirajan12/trusttrace.git
cd trusttrace\backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m trusttrace.demo
```

**With the website**, also needs Docker Desktop. After the steps above, in the same folder:

```powershell
.venv\Scripts\python -m trusttrace.manage init-env
docker compose -f ..\compose.yaml up -d --build --wait
docker compose -f ..\compose.yaml run --rm api python -m trusttrace.manage create-user YOUR-NAME --role admin
```

Open http://127.0.0.1:3000 and log in. `docker compose -f ..\compose.yaml down` stops it and keeps the data.

To fill the Snapshot Comparison screen, store an earlier state:

```powershell
docker compose -f ..\compose.yaml run --rm api python -m trusttrace.manage seed --as-of 2026-09-01
```

Working on the code, the assistant's settings and the tests: [docs/setup.md](docs/setup.md).

## Does it work?

It was measured on 30 made-up companies with planted problems, against rules written down beforehand. Three of four claims were supported. One failed:
the drift score warned about a week *later* than a very simple rule. Nothing was tested on real data.
One page with the numbers: [research summary](docs/research/summary.md).

## What is in it

| Area | State |
|---|---|
| Discovery, Authority DNA, breach rehearsal, containment, evidence ledger | Working and tested |
| Investigations: 19 rules, each with evidence, severity, confidence and what would make it wrong | Working and tested |
| Trust drift and trust debt with their history, solved problems included | Working and tested |
| Security Change Lab: planned projects before go-live, alone or together, with security gates and a safer version | Working and tested |
| Enterprise Register of a fictional bank: ten kinds of connected records, owners over time, open questions | Records and connections work and are tested |
| Access Governance for that bank: joining, moving, leaving, requests with approvals, emergency access, reviews, separate duties also through AI agents | Works and is tested. [Limits](docs/architecture/access-governance.md#limits) |
| Technology Risk for that bank: a method that can be changed, ratings with and without controls that explain themselves, decisions by two people, acceptance with an end | Works and is tested. [Limits](docs/architecture/technology-risk.md#limits) |
| Control Assurance for that bank: design and operation tested apart, evidence that is asked for, handed in and reviewed, deficiencies until a later test shows that they are gone | Works and is tested. [Limits](docs/architecture/control-assurance.md#limits) |
| Website with fifteen screens, trust graph on any date, comparison of dates and stored snapshots | Working and tested |
| Investigation packages as JSON and PDF, with an offline check | Working and tested |
| Research assistant: explains, compares fixes, suggests next checks | Working and tested, also with local models; never tried with a paid Claude request |
| Research Lab: published results and small experiments of your own | Working and tested |
| Storage in PostgreSQL, login and roles, policy server, logs, status page, Docker Compose | Working and tested; for use on one computer (no HTTPS, no alerts) |

Python, FastAPI, NetworkX, PostgreSQL and Open Policy Agent; Next.js, React and TypeScript.

## Known limits

- All measurements use fictional data that this project made itself, so they say little about real environments.
- About half of the hidden links found by timing are wrong. Two unrelated jobs on the same schedule look like a link. They are reported as
  low-confidence inferences.
- Undocumented work is protected if it recurs, even if it is unapproved. A patient attacker's activity could look like real work.
- The search for a fix does not try every combination, so it may miss a better one. How often was measured on made-up companies: see the audit of Phase 2.
- The assistant's sentences are checked for invented names, numbers, dates, incidents and serious words, not for wrong conclusions.
- Weights are judgement calls (`backend/trusttrace/config.py`), not industry standards.

## Read more

- **Understand it step by step:** the lessons in [docs/learn](docs/learn), starting with [the company and discovery](docs/learn/1-company-and-discovery.md)
- **How it is built:** [architecture](docs/architecture/architecture.md), [graph model](docs/architecture/graph-model.md),
  [enterprise register](docs/architecture/enterprise-register.md), [access governance](docs/architecture/access-governance.md), [technology risk](docs/architecture/technology-risk.md), [control assurance](docs/architecture/control-assurance.md),
  [API reference](docs/architecture/api.md), [threat model](docs/threat-model/threat-model.md)
- **Research:** [summary](docs/research/summary.md), [evaluation](docs/research/evaluation.md), [all results](docs/research/evaluation-results.md),
  [what is and is not new](docs/research/positioning.md)
- **Audits**, by the project itself and not by an outside party: [Phase 1](docs/audits/phase-1/README.md), [Phase 2](docs/audits/phase-2/README.md),
  [Phase 3](docs/audits/phase-3/README.md),
  and [what is missing for a bank](docs/audits/consolidated-gap-analysis.md)

## Licence

[MIT](LICENSE): use it, change it and pass it on, as long as the copyright notice stays. It comes without any warranty.
