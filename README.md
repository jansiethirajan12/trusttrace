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

### Database and API

Needs Docker Desktop. In the `backend` folder, once:

```powershell
.venv\Scripts\python -m trusttrace.manage init-env
docker compose -f ..\compose.yaml up -d --wait
.venv\Scripts\python -m trusttrace.manage migrate
.venv\Scripts\python -m trusttrace.manage seed
.venv\Scripts\python -m trusttrace.manage create-user YOUR-NAME --role admin
```

Then start it and open http://127.0.0.1:8000/docs:

```powershell
.venv\Scripts\python -m uvicorn trusttrace.api.app:create_app --factory
```

If you stored the company before the change lab existed, run `migrate`, then store it again with
`python -m trusttrace.manage seed --label with-projects`. The API always shows the newest snapshot.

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
Add `-n 6` to pytest to run them in parallel.

## Status

| Area | State |
|---|---|
| Synthetic company, discovery, Authority DNA, rehearsal, containment, evidence ledger, terminal demo | Working and tested |
| Trust drift, drift history, trust debt, terminal report | Working and tested |
| PostgreSQL storage, append-only records, API, login and roles | Working and tested; for use on one computer (no HTTPS) |
| Security change lab: five planned projects, before/after comparison, security gates, safer version | Working and tested |
| Website with eight screens, trust graph on any date, comparison of two dates | Working and tested |
| Research assistant: explanations, briefings, comparisons, hypotheses, next checks, own questions | Working and tested, also with local models; never tried with a paid Claude request |
| OPA, PDF export, comparison of stored snapshots, full Docker Compose, monitoring | Not built yet |
| Research experiments: three approaches, 30 companies per data set | Done on fictional data; three of four claims supported, one not: see `docs/evaluation.md` |

## Read next

Start with the lessons in `docs/learn/`, then `docs/architecture.md`, `threat-model.md`, `graph-model.md`, `positioning.md` and `evaluation.md`.

## Known limits

- The assistant's sentences are checked for invented names, numbers, dates and serious words, not for wrong conclusions.
- Two unrelated jobs on the same schedule look like a hidden link. They are reported as low-confidence inferences.
- All measurements use fictional data that this project made itself, so they say little about real environments.
- About half of the hidden links found by timing are wrong. The drift score reports slow accumulation later than a simple rule.
- Weights are judgement calls (`backend/trusttrace/config.py`), not industry standards.
- The containment search is greedy, so it may miss a better combination of fixes.
- Undocumented work is protected if it recurs, even if it is unapproved. A patient attacker's activity could look like real work.
