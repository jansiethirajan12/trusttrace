"""Checks who is calling before any endpoint runs."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..auth.accounts import Account, account_from_token
from ..db.records import audit
from ..governance.access.store import visible

_bearer = HTTPBearer(auto_error=False, description="Paste the token that /auth/login returned")


def need(capability: str) -> Callable[..., Account]:
    """Use as `Depends(need("view"))`. 401 means "we don't know who you are"; 403 means "you may not do this"."""

    def check(request: Request, sent: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> Account:
        state = request.app.state
        with state.db.begin() as conn:
            account = account_from_token(conn, sent.credentials, state.settings) if sent else None
            if account and not account.may(capability):
                audit(conn, account.username, "access.denied", f"{request.method} {request.url.path}", "refused",
                      needed=capability)
        request.state.user = account.username if account else None  # for the log line of this request
        if account is None:
            raise HTTPException(401, "log in first", {"WWW-Authenticate": "Bearer"})
        if not account.may(capability):
            raise HTTPException(403, f"your role ({account.role}) does not allow this")
        return account

    check.capability = capability  # read by reference.py, so the documents name the right roles
    return check


Viewer = Annotated[Account, Depends(need("view"))]
Simulator = Annotated[Account, Depends(need("simulate"))]
Recorder = Annotated[Account, Depends(need("record"))]
Manager = Annotated[Account, Depends(need("manage"))]


def member(request: Request, account: Viewer) -> None:
    """For every request about an organisation. A foreign one is answered exactly like one that does not exist."""
    org = request.path_params.get("org")
    if org is None:
        return
    with request.app.state.db.connect() as conn:
        if org not in visible(conn, account.username):
            raise HTTPException(404, f"no organisation called {org}")
