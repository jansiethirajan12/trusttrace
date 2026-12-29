"""Writes docs/architecture/api.md from the running code, so that the list of endpoints can never be out of date unnoticed:

    python -m trusttrace.api.reference
"""

from __future__ import annotations

from pathlib import Path

from ..auth.accounts import ROLES
from ..settings import Settings
from .app import create_app

FILE = Path(__file__).resolve().parents[3] / "docs" / "architecture" / "api.md"
HEAD = """# API reference

Written by `python -m trusttrace.api.reference`. Do not edit it by hand; a test compares it with the code.

While the API runs, http://127.0.0.1:8000/docs shows every field and lets you try each request.

- Log in with `POST /auth/login` and send the token you get as `Authorization: Bearer TOKEN`.
- 401 means "log in first", 403 "your role may not do this", 422 "the request does not make sense".
- 503 means that the database, the stored company or the policy server is missing. There is then no result, not a guess.
- An unexpected error (500) contains a reference. An administrator finds it in the log and under `/status`.
- No request changes a real system. Simulations work on a copy.
"""


def _roles(route) -> str:
    """Who may call it, read from the login check itself."""
    needed = {getattr(d.call, "capability", None) for d in route.dependant.dependencies} - {None}
    if not needed:
        return "everybody"
    allowed = [role for role, may in ROLES.items() if needed <= may]
    return ", ".join(allowed)


def _routes(router) -> list:
    """Every endpoint, also those of the routers that were added to the app."""
    out = []
    for r in router.routes:
        if hasattr(r, "original_router"):
            out += _routes(r.original_router)
        elif hasattr(r, "dependant"):
            out.append(r)
    return out


def render() -> str:
    app = create_app(Settings("sqlite://", "only-for-writing-the-reference-page"))
    paths, groups = app.openapi()["paths"], {}
    who = {(m, r.path): _roles(r) for r in _routes(app) for m in r.methods}
    for path, methods in paths.items():
        for method, info in methods.items():
            about = " ".join((info.get("description") or info["summary"]).split("\n\n")[0].split())
            sent = [f"`{p['name']}`" + ("" if p["required"] else " (optional)") for p in info.get("parameters", [])
                    if p["in"] == "query"]
            row = f"| `{method.upper()} {path}` | {about} | {', '.join(sent) or '-'} | {who[method.upper(), path]} |"
            groups.setdefault(info["tags"][0], []).append(row)
    text = HEAD
    for name, rows in groups.items():
        text += f"\n## {name.capitalize()}\n\n| Request | What it does | In the address | Who may |\n|---|---|---|---|\n"
        text += "\n".join(rows) + "\n"
    return text


if __name__ == "__main__":
    FILE.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {FILE}")
