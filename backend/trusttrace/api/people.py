"""Login, user management and the audit log."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from ..auth.accounts import AccountError, TooManyFailures, change_account, create_account, list_accounts, log_in, log_out
from ..db.records import read_audit
from .guard import Manager, Viewer

router = APIRouter()
Role = Literal["viewer", "analyst", "admin"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelled field is an error, not silently ignored

    @model_validator(mode="before")
    @classmethod
    def storable(cls, sent: object) -> object:
        def check(value: object) -> None:
            if isinstance(value, str) and "\x00" in value:
                raise ValueError("text contains a character that is not allowed")
            for part in value.values() if isinstance(value, dict) else value if isinstance(value, list) else ():
                check(part)

        check(sent)
        return sent


class Login(Body):
    username: str = Field(max_length=200)
    password: SecretStr = Field(max_length=200)


class NewUser(Body):
    username: str
    password: SecretStr
    role: Role = "viewer"


class UserChange(Body):
    role: Role | None = None
    active: bool | None = None
    password: SecretStr | None = None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int


class User(BaseModel):
    username: str
    role: Role
    active: bool


@router.post("/auth/login", tags=["login"])
def login(body: Login, request: Request) -> Token:
    """Swap a username and password for a token."""
    state = request.app.state
    address = request.client.host if request.client else "unknown"
    try:
        token = log_in(state.db, body.username, body.password.get_secret_value(), address, state.settings)
    except TooManyFailures:
        raise HTTPException(429, "too many failed attempts, wait 15 minutes") from None
    if token is None:
        raise HTTPException(401, "wrong username or password")  # never says which of the two
    return Token(access_token=token, expires_in_minutes=state.settings.token_minutes)


@router.post("/auth/logout", status_code=204, tags=["login"])
def logout(request: Request, account: Viewer) -> None:
    """End this login, and every other one of the same account. Older tokens are refused from now on."""
    with request.app.state.db.begin() as conn:
        log_out(conn, account.username)


@router.get("/auth/me", tags=["login"])
def me(account: Viewer) -> User:
    """Who the token belongs to."""
    return User(**vars(account))


@router.get("/users", tags=["administration"])
def users(request: Request, _: Manager) -> list[User]:
    """Everybody who can log in, without passwords."""
    with request.app.state.db.connect() as conn:
        return [User(**vars(a)) for a in list_accounts(conn)]


@router.post("/users", status_code=201, tags=["administration"])
def add_user(body: NewUser, request: Request, admin: Manager) -> User:
    """Create a login."""
    try:
        with request.app.state.db.begin() as conn:
            made = create_account(conn, body.username, body.password.get_secret_value(), body.role, by=admin.username)
    except AccountError as e:
        raise HTTPException(422, str(e)) from None
    return User(**vars(made))


@router.patch("/users/{username}", tags=["administration"])
def change_user(username: str, body: UserChange, request: Request, admin: Manager) -> User:
    """Change a role or password, or disable a login. Older tokens stop working where that matters."""
    password = body.password.get_secret_value() if body.password else None
    try:
        with request.app.state.db.begin() as conn:
            changed = change_account(conn, username, admin.username, body.role, body.active, password)
    except AccountError as e:
        raise HTTPException(422, str(e)) from None
    return User(**vars(changed))


@router.get("/audit", tags=["administration"])
def audit_log(request: Request, _: Manager, limit: Annotated[int, Query(ge=1, le=500)] = 100,
              before: Annotated[int | None, Query(ge=1, le=2**31 - 1)] = None) -> list[dict]:
    """Who did what, newest first. Pass the last id as `before` to read further back."""
    with request.app.state.db.connect() as conn:
        return read_audit(conn, limit, before)
