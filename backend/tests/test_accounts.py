from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta

import jwt
import pytest
import sqlalchemy as sa

from trusttrace.auth import accounts
from trusttrace.auth.accounts import (
    MAX_FAILURES,
    AccountError,
    TooManyFailures,
    account_from_token,
    change_account,
    create_account,
    log_in,
)
from trusttrace.auth.secrets import check_password, hash_password, make_token, read_token
from trusttrace.db import tables as t
from trusttrace.db.records import read_audit
from trusttrace.settings import Settings

SETTINGS = Settings("sqlite://", "test-secret-" * 4)
GOOD = "correct horse battery"


@pytest.fixture
def people(db):
    with db.begin() as conn:
        create_account(conn, "root", GOOD, "admin", by="test")
        create_account(conn, "ana", GOOD, "analyst", by="test")
    return db


def test_password_hashes_are_salted_and_checked():
    one, two = hash_password(GOOD), hash_password(GOOD)
    assert one != two and GOOD not in one
    assert check_password(GOOD, one) and check_password(GOOD, two)
    assert not check_password(GOOD + "x", one)


@pytest.mark.parametrize("claims, secret, algorithm", [
    ({}, "another-secret-" * 4, "HS256"),
    ({}, "", "none"),
    ({"exp": datetime.now(UTC) - timedelta(minutes=1)}, SETTINGS.jwt_secret, "HS256"),
    ({"iss": "someone-else"}, SETTINGS.jwt_secret, "HS256"),
], ids=["wrong key", "unsigned", "expired", "wrong issuer"])
def test_bad_tokens_are_refused(claims, secret, algorithm):
    base = {"sub": "root", "ver": 1, "iss": "trusttrace", "exp": datetime.now(UTC) + timedelta(hours=1)}
    assert read_token(jwt.encode(base, SETTINGS.jwt_secret, "HS256"), SETTINGS) == ("root", 1)
    assert read_token(jwt.encode({**base, **claims}, secret, algorithm), SETTINGS) is None


def test_login_gives_a_working_token(people):
    token = log_in(people, " Ana ", GOOD, "local", SETTINGS)
    with people.connect() as conn:
        account = account_from_token(conn, token, SETTINGS)
    assert account.username == "ana" and account.may("simulate") and not account.may("manage")


def test_repeated_failures_lock_the_name_even_for_the_right_password(people):
    for _ in range(MAX_FAILURES):
        assert log_in(people, "ana", "wrong password", "local", SETTINGS) is None
    with pytest.raises(TooManyFailures):
        log_in(people, "ana", GOOD, "local", SETTINGS)
    assert log_in(people, "root", GOOD, "local", SETTINGS)  # others are not affected


@pytest.mark.parametrize("processes", ["one", "several"])
def test_many_attempts_at_once_get_no_more_answers_than_one_by_one(people, monkeypatch, processes):
    """G-SEC-01: failures were counted before the slow password check, so twenty attempts at once all got an answer."""
    if processes == "several":  # without the lock inside this process, the database alone has to keep the order
        if people.dialect.name == "sqlite":
            pytest.skip("several API processes need PostgreSQL")
        monkeypatch.setattr(accounts, "_one_at_a_time", nullcontext())

    def attempt(password):
        try:
            return log_in(people, "ana", password, "local", SETTINGS)
        except TooManyFailures:
            return "locked"

    with ThreadPoolExecutor(20) as pool:
        answers = list(pool.map(attempt, [f"wrong password {n}" for n in range(20)]))
    assert (answers.count(None), answers.count("locked")) == (MAX_FAILURES, 20 - MAX_FAILURES)
    assert attempt(GOOD) == "locked"


def test_unknown_names_are_treated_like_known_ones(people):
    for _ in range(MAX_FAILURES):
        assert log_in(people, "nobody", "wrong password", "local", SETTINGS) is None
    with pytest.raises(TooManyFailures):
        log_in(people, "nobody", "wrong password", "local", SETTINGS)


@pytest.mark.parametrize("change", [{"active": False}, {"password": "a brand new password"}])
def test_disabling_or_new_password_ends_existing_logins(people, change):
    token = make_token("ana", 1, SETTINGS)
    with people.begin() as conn:
        assert account_from_token(conn, token, SETTINGS)
        change_account(conn, "ana", "root", **change)
        assert account_from_token(conn, token, SETTINGS) is None


def test_role_change_applies_to_existing_logins_at_once(people):
    token = make_token("ana", 1, SETTINGS)
    with people.begin() as conn:
        change_account(conn, "ana", "root", role="viewer")
        assert not account_from_token(conn, token, SETTINGS).may("simulate")


@pytest.mark.parametrize("change", [{"active": False}, {"role": "viewer"}])
def test_last_administrator_cannot_be_removed(people, change):
    with people.begin() as conn, pytest.raises(AccountError, match="last administrator"):
        change_account(conn, "root", "root", **change)


@pytest.mark.parametrize("name, password, role", [
    ("ana", GOOD, "viewer"), ("Bad Name", GOOD, "viewer"), ("bob", "short", "viewer"), ("bob", GOOD, "owner")])
def test_invalid_accounts_are_refused(people, name, password, role):
    with people.begin() as conn, pytest.raises(AccountError):
        create_account(conn, name, password, role, by="test")


def test_passwords_never_reach_the_audit_log(people):
    log_in(people, "my secret password", "x" * 20, "local", SETTINGS)  # password typed into the wrong box
    log_in(people, "ana", "guessed-password", "local", SETTINGS)
    with people.begin() as conn:
        change_account(conn, "ana", "root", password="a brand new password")
        text = str(read_audit(conn))
    assert "my secret password" not in text and "guessed-password" not in text and "brand new" not in text
    assert "(invalid)" in text and "password_hash" in text  # it does record that the password was changed


def test_database_itself_refuses_an_unknown_role(people):
    with pytest.raises(sa.exc.IntegrityError), people.begin() as conn:
        conn.execute(sa.update(t.users).values(role="superuser"))
