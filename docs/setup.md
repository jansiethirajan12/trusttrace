# Working on the code

For only trying TrustTrace, the [README](../README.md) is enough. The commands are for Windows, and `backend` needs the `.venv` from there.

## Terminal programs
In the `backend` folder:

```powershell
.venv\Scripts\python -m trusttrace.demo
.venv\Scripts\python -m trusttrace.watch
.venv\Scripts\python -m trusttrace.changes
```

The five-step demo, then drift and debt, then the planned projects.

## Database and API
Needs Docker Desktop. If the whole system is running, stop the API and website in Docker first, because they use the same addresses:
`docker compose -f ..\compose.yaml stop api web`.

In the `backend` folder, once (skip `init-env` if you have a `.env` already):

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
`python -m trusttrace.manage seed --label with-projects`. The API shows the latest state of the company; if two describe the same day, the one
stored later.

If you stored the company before the Enterprise Register, Access Governance or Technology Risk existed, run `migrate`, then `python -m
trusttrace.manage seed-bank`. It adds
only what is missing. Docker Compose does both itself.

Every login sees the fictional bank. An organisation of your own is seen only by its members:
`python -m trusttrace.manage add-member ORGANISATION LOGIN --person human:SOMEBODY`. Without `--person`, the login can look but not decide.

To check whether any stored source record was altered, run `python -m trusttrace.manage check-records`.

## Website
Needs Node.js 24.15 or newer (not 25), and the database and API from above. In a second terminal, in the `frontend` folder:

```powershell
npm install
npm run dev
```

Open http://127.0.0.1:3000 and log in with the user you created. `npm test`, `npm run types` and `npm run lint` check it.
If the API runs somewhere else, set `TRUSTTRACE_API_URL` before starting the website.

## Research assistant
Works without any AI model. To let one write the text, see the settings in `.env.example` and [lesson 9](learn/9-assistant.md). Ollama runs on your
computer and is free; Claude costs money and receives the facts over the internet. The assistant cannot use Ollama from inside Docker; start the
API yourself for that.

## Tests
In the `backend` folder, `.venv\Scripts\python -m pytest -n 6` runs the Python tests on six processor cores at once.

They use SQLite unless `TRUSTTRACE_TEST_POSTGRES` holds the URL of a PostgreSQL test database; then they use both.
`TRUSTTRACE_TEST_OPA` does the same for a policy server: `backend/tests/test_policy.py` shows how to start one.

Two programs in `frontend/e2e` use the running system in a real browser: `demo.mjs` checks the five-minute demo and takes the pictures of the
README, `walkthrough.mjs` goes through all screens. Their first lines say how to start them.

### On GitHub
After every push, `.github/workflows/checks.yml` runs all of this on Linux: the Python tests with both databases and the policy server, the website
tests, and both browser programs on a freshly built system. The results are on the **Actions** page of the repository. If the browser part fails,
its pictures can be downloaded there for a week. For a private repository, GitHub counts these minutes against a free monthly amount.
