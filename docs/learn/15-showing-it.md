# Lesson 15: Show it, and let a machine check it

**Files:** `.github/workflows/checks.yml`, `frontend/e2e/demo.mjs`, `docs/demo/README.md`, `docs/research/summary.md`

## 1. "It works on my computer"
Until now all tests ran on one Windows computer, and only when somebody started them. Both can hide mistakes: a file that was never committed, or a
program that happens to be installed.

**Continuous integration** (CI) means: after every push, a fresh computer downloads the project, installs it, and runs the tests. GitHub lends that
computer, a Linux machine, and throws it away afterwards. The file `checks.yml` tells it what to do.

| Job | What it does |
|---|---|
| `backend` | Code style, policy tests and Python tests, with SQLite, PostgreSQL and the policy server |
| `website` | Types, code style and website tests |
| `whole-system` | Starts everything as the README says, then uses it in a real browser |

The jobs run at the same time, and none needs another one's result.

## 2. A robot that can be tricked
Those jobs run code written by strangers, for example the action that installs Python. This is the problem of this project in small: who gets which power,
and who agreed? So:

- `permissions: contents: read`: the job's key can read the project, not change it.
- `persist-credentials: false`: that key is not left behind for later steps.
- Actions are named by their **commit** (`@3d3c42e…`), not by a version name. A name can be moved to other code, a commit cannot.
- No secrets are stored. The login for the browser test is invented in each run.

## 3. Documents can be wrong too
The demo script says "exposure falls from 20 to 5". If somebody changes the engine, that sentence becomes false, and you would notice it in front of an audience.

So `demo.mjs` clicks through the script and compares the numbers. A test compares the table in the research summary with the stored results. Another one
follows every link between the documents. A check is only as good as what it looks at: nobody checks the sentences *around* the numbers.

## 4. Showing a failed claim
The summary puts "not supported" into the same table as the successes. That is not modesty. A reader who finds the failure alone stops believing the
rest. A reader who hears it from you knows how to read the other three.

## Try this
1. In `docs/research/summary.md`, change `96.2%` to `97.2%` and run `pytest tests/test_research_results.py`. Which test notices? Change it back.
2. After a push, open the **Actions** page on GitHub and find the job that took longest.
3. Present the five steps to somebody who knows nothing about security. Where do they ask first?

## Check yourself
1. Why does a green tick on GitHub not prove that TrustTrace is right?
2. Why is a commit a safer name than a version?
3. Which sentence in the demo keeps a simulation from sounding like a fact?

## Limits
- Python packages are installed in their newest version, so a new release of one of them can turn the tick red without any change here.
- The 82-of-100 check with deliberate mistakes and the full research run take too long for every push. They are still started by hand.
- The pictures of the README are not compared automatically. After changing a screen, take them again with `demo.mjs`.
