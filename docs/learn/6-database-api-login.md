# Lesson 6: Database, API and login

**Files:** `settings.py`, `manage.py`, `db/`, `auth/`, `api/`, and `compose.yaml` in the project root

Until now everything lived in memory and vanished when the program ended. This phase gives TrustTrace a memory (database),
a door (API) and a lock on that door (login). The engines did not change at all.

## Start it
Docker Desktop must be running. From the `backend` folder, once:

```powershell
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m trusttrace.manage init-env
docker compose -f ..\compose.yaml up -d --wait
.venv\Scripts\python -m trusttrace.manage migrate
.venv\Scripts\python -m trusttrace.manage seed
.venv\Scripts\python -m trusttrace.manage create-user jansi --role admin
```

Then, every time: `.venv\Scripts\python -m uvicorn trusttrace.api.app:create_app --factory`

Open http://127.0.0.1:8000/docs. Run `/auth/login`, copy the token, click **Authorize** and paste it. Now every endpoint works.

## What happens when you ask for /graph
1. **Guard** (`api/guard.py`): is the token genuine, is the account still active, may this role look? If not, stop here.
2. **Analysis** (`api/analysis.py`): load the newest snapshot, run the engines once, keep the result.
3. **Endpoint** (`api/company.py`): turn the result into JSON.

The endpoints calculate nothing themselves. That is why the terminal, the API and later the website can never disagree.

## Database: why it is built this way
- **Snapshot:** one complete copy of the company at one moment, never edited. Two snapshots can be compared later.
- **Migration:** a numbered change to the tables. Everyone who runs the same migrations gets the same tables. A test checks
  that the migrations and the code agree.
- **Foreign key:** "this value must exist over there". A permission for an unknown account is rejected.
- **Events have no foreign key, on purpose.** Logs mention accounts the registry has never heard of. Those are what we hunt
  for, so rejecting them would throw away the evidence.
- **Ground truth is never stored.** Otherwise an engine could read the answers.

## Append-only: two defences
1. A database trigger refuses to change or delete ledger and audit rows.
2. A database administrator can switch the trigger off. The hash chain still shows that something changed.

Someone who can do both *and* rebuild every hash is only caught if you saved the head hash elsewhere. That is what
`/ledger/verify?expected_head=...` is for.

## Login: what happens and why
| Step | Why |
|---|---|
| Passwords are stored as slow, salted hashes | A stolen database does not reveal them, and guessing is expensive |
| Unknown usernames take as long as known ones | Otherwise the delay reveals which names exist |
| Five failures lock that name for 15 minutes | Stops guessing |
| The token is signed but not secret | Anyone can read it, nobody can alter it |
| The role is read from the database on every request | Demoting someone works at once, not when the token expires |

**401** means "I don't know who you are". **403** means "I know you, and you may not do this".

| Role | View | Simulate and record findings | Manage users, read the audit log |
|---|---|---|---|
| viewer | yes | no | no |
| analyst | yes | yes | no |
| admin | yes | yes | yes |

## Three mistakes this design prevents
- **A typo that looks safe.** Revoking a permission that does not exist breaks nothing, so it would look like a perfect fix.
  The API answers with an error instead.
- **An invented finding.** You can ask the server to investigate, but you cannot send it a finding. It records only its own.
- **A forgotten lock.** One test reads the list of endpoints from the app itself. Add one without a login check and it fails.

## What this cannot do
- Traffic is not encrypted (no HTTPS), so run it only on your own computer for now.
- Anyone can lock someone else's name for 15 minutes by failing five times. That is the price of a simple lock.
- Many guesses sent at the same instant can slip a few past the limit of five.
- Logging out only means forgetting the token. It stays valid until it expires, unless the account is disabled or its
  password changes.
- The API uses only the newest snapshot. Comparing two comes later.
- OPA policies are not connected yet. Roles are checked in Python.

## Try it
Log in as an admin, create a viewer, and call `/simulations/rehearse` as that viewer. Then read `/audit` as the admin.
What was recorded, and which code wrote it?

## Can you explain it?
Why does the token contain your name but not your role?
