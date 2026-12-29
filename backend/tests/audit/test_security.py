"""AUDIT B: attacks on our own API, on this computer and with test data only. Not a penetration test by a third party."""

import json
import re
from dataclasses import replace
from pathlib import Path
from urllib.parse import quote

import pytest

from trusttrace.auth.secrets import make_token
from trusttrace.seeding import seed

OPEN = {("post", "/auth/login"), ("get", "/health")}


def test_p1_017_text_that_the_database_cannot_store_is_refused_not_a_crash(running):
    """PostgreSQL cannot store the character with number 0. Anybody could cause errors with it, even without a login."""
    assert running.stranger.post("/auth/login", json={"username": "a\x00b", "password": "x"}).status_code in (401, 422)
    assert running.admin.patch("/users/a%00b", json={"role": "viewer"}).status_code in (400, 422)
    assert running.viewer.patch("/users/a%00b", json={"role": "viewer"}).status_code in (400, 403)
    assert running.viewer.get("/identities/agent%00").status_code in (400, 404)
    assert running.analyst.post("/findings", json={"identity": "a\x00"}).status_code in (404, 422)


@pytest.mark.parametrize("path", ["/audit?before=99999999999999999999999", "/findings/99999999999999999999999",
                                  "/findings/99999999999999999999999/package"])
def test_p1_018_a_number_too_large_for_the_database_is_refused(running, path):
    assert running.admin.get(path).status_code in (404, 422)


def test_p1_019_a_huge_request_is_refused(running):
    big = json.dumps({"username": "x" * 1_100_000, "password": "x"})
    assert running.stranger.post("/auth/login", content=big).status_code == 413

    def parts():  # sent without announcing the size
        for _ in range(10):
            yield b"x" * 200_000
    assert running.stranger.post("/auth/login", content=parts()).status_code == 413


@pytest.mark.parametrize("path", ["/audit?before=-1", "/audit?limit=0", "/audit?limit=501", "/audit?before=x"])
def test_limits_are_checked(running, path):
    assert running.admin.get(path).status_code == 422


@pytest.mark.parametrize("text", [
    "' OR '1'='1", "'; DROP TABLE users; --", "../../etc/passwd", "${jndi:ldap://x}", "<script>alert(1)</script>",
    "%s%s%n", "\u202egnp.exe", "\U0001f600" * 50, "a" * 5000])
def test_hostile_text_is_only_ever_text(running, text):
    raw = quote(text, safe="")
    for path in (f"/identities/{raw}", f"/evidence/{raw}", f"/identities/{raw}/authority"):
        assert running.viewer.get(path).status_code in (404, 422)
    assert running.viewer.get(f"/identities?q={raw}").status_code in (200, 422)
    assert running.analyst.post("/simulations/rehearse", json={"identity": text}).status_code in (404, 422)
    assert running.viewer.get("/overview").status_code == 200  # still there


def test_every_endpoint_needs_a_login_except_two(running):
    seen = set()
    for path, methods in running.app.openapi()["paths"].items():
        for method in methods:
            status = running.stranger.request(method, re.sub(r"\{.*?\}", "1", path)).status_code
            assert (status != 401) == ((method, path) in OPEN), (method, path, status)
            seen.add((method, path))
    assert len(seen) > 30 and OPEN <= seen


@pytest.mark.parametrize("token", [
    "", "x", "a.b.c", "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJhZG1pbiIsInYiOjEsImV4cCI6OTk5OTk5OTk5OX0."])
def test_forged_tokens_are_refused(running, token):
    assert running.stranger.get("/overview", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_a_token_signed_with_another_key_is_refused(running):
    real = running.app.state.settings
    fake = make_token("admin", 1, replace(real, jwt_secret="another-secret-" * 4))
    good = make_token("admin", 1, real)
    codes = [running.stranger.get("/users", headers={"Authorization": f"Bearer {t}"}).status_code for t in (fake, good)]
    assert codes == [401, 200]


def test_a_login_loses_its_power_at_once(api):
    seed(api.db, 7)
    assert api.analyst.get("/overview").status_code == 200
    assert api.admin.patch("/users/analyst", json={"role": "viewer"}).status_code == 200
    assert api.analyst.post("/findings", json={"identity": "agent:ledger-sweeper"}).status_code == 403
    assert api.admin.patch("/users/analyst", json={"active": False}).status_code == 200
    assert api.analyst.get("/overview").status_code == 401


def test_nobody_can_raise_their_own_role(running):
    new = {"username": "x-new", "password": "long enough password", "role": "admin"}
    for who in (running.viewer, running.analyst):
        assert who.patch("/users/viewer", json={"role": "admin"}).status_code == 403
        assert who.post("/users", json=new).status_code == 403


def test_errors_reveal_nothing_about_the_inside(running):
    for answer in (running.viewer.get("/identities/nobody"), running.stranger.get("/overview"),
                   running.analyst.post("/findings", json={"identity": 5}),
                   running.stranger.post("/auth/login", json={"username": "u", "password": ["my-secret-password"]})):
        inside = ("Traceback", "sqlalchemy", "SELECT", "site-packages", "my-secret-password")
        assert not [w for w in inside if w in answer.text]


def test_no_secret_is_part_of_the_project():
    root = Path(__file__).resolve().parents[3]
    secret = re.compile(r"(sk-ant-api|ghp_[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY)")
    kinds = {".py", ".ts", ".tsx", ".md", ".rego", ".json", ".yaml", ".txt"}
    for folder in ("backend/trusttrace", "backend/tests", "frontend/src", "docs", "policies"):
        for file in (root / folder).rglob("*"):
            if file.suffix in kinds and file != Path(__file__).resolve():
                assert not secret.search(file.read_text(encoding="utf-8")), file
