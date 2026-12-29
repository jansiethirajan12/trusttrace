# Lesson 8: The Workbench, and React from the basics

**Files:** `frontend/src/` and, on the Python side, `engine/graph.py`, `engine/behaviour.py`

You know Python, so each new idea below comes with its Python cousin.

## Start it
You need three things running: the database, the API (lesson 6) and the website. In a new terminal, in the `frontend` folder:

```powershell
npm install
npm run dev
```

Open http://127.0.0.1:3000 and log in with the account you made in lesson 6. Use a role of `analyst` or `admin`; a `viewer`
can read but not start simulations.

## The tools
| Tool | What it does | Python cousin |
|---|---|---|
| TypeScript | JavaScript with types, checked before it runs | type hints plus a strict checker |
| React | Turns data into what you see | a template that redraws itself |
| Next.js | Serves the pages and runs a small server | FastAPI for web pages |
| Tailwind | Styling through short class names | none |
| React Flow | Draws the map | none |
| Vitest | Runs the tests | pytest |

## React in five ideas
**1. A component is a function that returns what to draw.** The part in `<...>` is called JSX.

```tsx
function Verdict({ verdict }: { verdict: string }) {
  return <span>{verdict}</span>;
}
```

You use it like a tag: `<Verdict verdict="ready" />`. The values you pass in are called **props**: they are its arguments.

**2. State is memory that redraws.** An ordinary variable is forgotten each time the function runs. `useState` remembers, and
changing it makes React run the function again.

```tsx
const [search, setSearch] = useState("");
```

You never edit the page yourself. You change the state, and the page follows. That is the most important idea in React.

**3. Data flows down, events flow up.** In `investigation.tsx` the list receives `rows` and reports a click through `onChoose`.
It does not know what happens next.

**4. An effect is for the world outside.** Loading data is outside, so `use-api.ts` does it in `useEffect`. If you click
quickly from one identity to another, the slow first answer must not replace the second. That is what `current = false` is for.

**5. Functions starting with `use` are hooks.** They must be called at the top of a component, never inside an `if`.

## Follow one click
You choose `agent:ledger-sweeper` in Authority DNA.

1. `onChoose` puts `?identity=agent:ledger-sweeper` in the address. The address *is* the state, so the back button works and
   the next screen knows whom you are looking at.
2. The component runs again and calls `useApi("/identities/.../authority")`.
3. The browser asks **the website's own server**, not the API.
4. `api/[...path]/route.ts` adds your login token and passes the question on to FastAPI.
5. The answer becomes state, and React draws it.

No screen calculates a score or a route. Python does that, and the screen shows it. So there is one place to check the logic.

## Why the login takes a detour
If page scripts could read your token, one malicious script could steal it. So the token sits in an `HttpOnly` cookie, which
the browser sends but no script can read. Only the website's server opens it.

Cookies bring a different danger: another website could make your browser send a request here. So every request that starts
something must come from this site (`isFromThisSite`), and the cookie is `SameSite=Strict`.

## Colour means one thing
| Look | Meaning |
|---|---|
| Blue line | declared: the registry says so |
| Green line | observed: the logs show it |
| Amber, dashed | inferred: a guess with a confidence |
| Violet, dotted | simulated: it never happened |

The word is always there too, so nobody has to rely on colour.

## What is new in Python
- **`graph_at(date)`** rebuilds the trust graph for any day, and `compare` lists what appeared, disappeared or changed. On the
  map, set "Mark what is new since" to 1 August 2026 and the forgotten agent lights up.
- **`compare_behaviour`** puts approved, held and actually used permissions side by side.

## How the tests stay honest
`backend/tests/test_workbench_samples.py` stores real API answers in `frontend/src/samples`. The website is tested on those,
and TypeScript checks its types against them. If the API changes, the Python test fails until the samples are refreshed. So the
website cannot be tested against an API that no longer exists.

## Try this
1. Do the signature demo: Trust Universe, `ledger-sweeper`, "Trace its authority", "Rehearse a breach", "Find the smallest
   safe fix", "Record this finding".
2. In the Change Lab, plan a service account that reads `data:payroll`, first without and then with an approver.
3. Change a sentence in `frontend/src/components/research.tsx` and save. The page updates by itself.

## Check yourself
1. What happens on screen when you change an ordinary variable instead of state?
2. Why does the browser never talk to FastAPI directly?
3. Why does "Record this finding" send only the name of the identity, not the result?

## Limits
- A past date shows what we know *today* about that day. Owners and drift scores on the map are always today's.
- Logging out removes the cookie. A token copied before that still works until it runs out (60 minutes by default).
- The page rules (Content-Security-Policy) must allow inline scripts, because Next.js uses them.
- Two *stored* snapshots cannot be compared yet, only two dates within one.
- The Research Lab shows ten experiments as pending, because none has been run. PDF export is not built.
