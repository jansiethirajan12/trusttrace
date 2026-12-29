# TrustTrace

Discover hidden trust → reconstruct authority → rehearse compromise → find the safest containment → prove it.

A research prototype on fully fictional data. It recommends; it never changes a real system.

## Run it (Windows, Python 3.12)

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m trusttrace.demo
.venv\Scripts\python -m trusttrace.watch
.venv\Scripts\python -m trusttrace.changes
.venv\Scripts\python -m pytest
```

### Everything at once, with Docker

Needs Docker Desktop. After the steps above, in the `backend` folder:

```powershell
.venv\Scripts\python -m trusttrace.manage init-env
docker compose -f ..\compose.yaml up -d --build --wait
docker compose -f ..\compose.yaml run --rm api python -m trusttrace.manage create-user YOUR-NAME --role admin
```

Open http://127.0.0.1:3000 and log in. This starts the database, the policy server, the API and the website, and stores the
fictional company. `docker compose -f ..\compose.yaml down` stops it and keeps the data. The rest of this page is for working on
the code. The assistant cannot use Ollama from inside Docker; start the API yourself for that.

To check whether any stored source record was altered, run `python -m trusttrace.manage check-records` in the same way.

To fill the Snapshot Comparison screen, store an earlier state:

```powershell
docker compose -f ..\compose.yaml run --rm api python -m trusttrace.manage seed --as-of 2026-09-01
```

### Database and API

Needs Docker Desktop. In the `backend` folder, once (skip `init-env` if you have a `.env` already):

```powershell
.venv\Scripts\python -m trusttrace.manage init-env
docker compose -f ..\compose.yaml up -d --wait db
.venv\Scripts\python -m trusttrace.manage migrate
.venv\Scripts\python -m trusttrace.manage seed
.venv\Scripts\python -m trusttrace.manage create-user YOUR-NAME --role admin
```

Then start it and open http://127.0.0.1:8000/docs:

```powershell
.venv\Scripts\python -m uvicorn trusttrace.api.app:create_app --factory
```

If you stored the company before the change lab existed, run `migrate`, then store it again with
`python -m trusttrace.manage seed --label with-projects`. The API shows the latest state of the company; if two describe the same day, the one stored later.

### Website

Needs Node.js 24.15 or newer (not 25), and the database and API from above. In a second terminal, in the `frontend` folder:

```powershell
npm install
npm run dev
```

Open http://127.0.0.1:3000 and log in with the user you created. `npm test`, `npm run types` and `npm run lint` check it.
If the API runs somewhere else, set `TRUSTTRACE_API_URL` before starting the website.

### Research assistant

Works without any AI model. To let one write the text, see the settings in `.env.example` and lesson 9. Ollama runs on your
computer and is free; Claude costs money and receives the facts over the internet.

### Tests

Python tests use SQLite unless `TRUSTTRACE_TEST_POSTGRES` holds the URL of a PostgreSQL test database; then they use both.
`TRUSTTRACE_TEST_OPA` does the same for a policy server: `tests/test_policy.py` shows how to start one.
Add `-n 6` to pytest to run them in parallel.

## Status

| Area | State |
|---|---|
| Synthetic company, discovery, Authority DNA, rehearsal, containment, evidence ledger, terminal demo | Working and tested |
| Trust drift and trust debt with their history, solved problems included | Working and tested |
| PostgreSQL storage, append-only records, API, login and roles | Working and tested; for use on one computer (no HTTPS) |
| Security change lab: seven planned projects, before/after comparison, security gates, safer version, several projects together | Working and tested |
| Investigations: 19 rules, each with evidence in order of time, severity, confidence and what would make it wrong | Working and tested |
| Attenuation check of every delegation; running copies of agents against an inventory | Working and tested |
| Hash per stored company and per cited record, so altered source records are noticed | Working and tested |
| Website with eleven screens, trust graph on any date, comparison of two dates | Working and tested |
| Research assistant: explanations, briefings, comparisons, fixes weighed against each other, hypotheses, next checks, own questions | Working and tested, also with local models; never tried with a paid Claude request |
| Comparison of stored snapshots; investigation packages as JSON and PDF with an offline check | Working and tested |
| Security gates judged by an OPA policy, or by the same rules built in | Working and tested |
| Logs, error references, status page for administrators, optional OpenTelemetry traces | Working and tested; nothing sends alerts |
| The whole system in Docker Compose | Working and tested on one Windows computer |
| Small experiments of your own from the Research Lab, with a report and the command that repeats them | Working and tested |
| Research experiments: three approaches, 30 companies per data set | Done on fictional data; three of four claims supported, one not: see `docs/research/evaluation.md` |

## Audit

The core was audited by the project itself, not by an outside party: [reports, findings register and exit report](docs/audits/phase-1/README.md).

The second half, rehearsal, containment, drift and debt, was audited the same way: [Phase 2](docs/audits/phase-2/README.md).
So were the change lab, the evidence, the assistant and the Research Lab: [Phase 3](docs/audits/phase-3/README.md).

## Read next

Start with the lessons in `docs/learn/`. Then:

- [Architecture](docs/architecture/architecture.md), [graph model](docs/architecture/graph-model.md) and [API reference](docs/architecture/api.md)
- [Threat model](docs/threat-model/threat-model.md)
- Research: [evaluation](docs/research/evaluation.md), [all results](docs/research/evaluation-results.md) and [what is and is not new](docs/research/positioning.md)
- Audits: [Phase 1](docs/audits/phase-1/README.md), [Phase 2](docs/audits/phase-2/README.md), [Phase 3](docs/audits/phase-3/README.md)

## Known limits

- The assistant's sentences are checked for invented names, numbers, dates, incidents and serious words, not for wrong conclusions.
- Two unrelated jobs on the same schedule look like a hidden link. They are reported as low-confidence inferences.
- All measurements use fictional data that this project made itself, so they say little about real environments.
- About half of the hidden links found by timing are wrong. The drift score reports slow accumulation later than a simple rule.
- Weights are judgement calls (`backend/trusttrace/config.py`), not industry standards.
- The search for a fix does not try every combination, so it may miss a better one. How often was measured on made-up companies: see the audit of Phase 2.
- Undocumented work is protected if it recurs, even if it is unapproved. A patient attacker's activity could look like real work.
