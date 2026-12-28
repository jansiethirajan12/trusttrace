from apitools import PASSWORD

PUBLIC = {"/health", "/auth/login"}


def test_login_then_use_the_token(api):
    answer = api.stranger.post("/auth/login", json={"username": "ana", "password": PASSWORD})
    assert answer.status_code == 401
    answer = api.stranger.post("/auth/login", json={"username": "analyst", "password": PASSWORD})
    token = answer.json()["access_token"]
    me = api.stranger.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json() == {"username": "analyst", "role": "analyst", "active": True}


def test_locked_after_repeated_failures(api):
    wrong = {"username": "viewer", "password": "not the password"}
    codes = [api.stranger.post("/auth/login", json=wrong).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_every_endpoint_except_the_public_ones_needs_a_login(api):
    """Reads the endpoint list from the app itself, so a new endpoint without a check fails here."""
    paths = api.app.openapi()["paths"]
    checked = 0
    for path, methods in paths.items():
        for method in methods:
            if path not in PUBLIC:
                for headers in ({}, {"Authorization": "Bearer nonsense"}):
                    assert api.stranger.request(method, path, headers=headers).status_code == 401, (method, path)
                checked += 1
    assert checked >= 5


def test_only_administrators_manage_users_and_refusals_are_audited(api):
    new = {"username": "bob", "password": PASSWORD, "role": "admin"}
    for client in (api.viewer, api.analyst):
        assert client.post("/users", json=new).status_code == 403
        assert client.get("/audit").status_code == 403
    assert api.admin.post("/users", json=new).status_code == 201
    log = api.admin.get("/audit").json()
    assert [r["actor"] for r in log if r["action"] == "access.denied"] == ["analyst", "analyst", "viewer", "viewer"]
    assert PASSWORD not in str(log)


def test_user_list_never_contains_password_hashes(api):
    text = api.admin.get("/users").text
    assert "analyst" in text and "scrypt" not in text and "hash" not in text


def test_disabled_user_is_out_immediately(api):
    assert api.viewer.get("/auth/me").status_code == 200
    assert api.admin.patch("/users/viewer", json={"active": False}).status_code == 200
    assert api.viewer.get("/auth/me").status_code == 401


def test_bad_input_is_refused_without_repeating_the_password(api):
    answer = api.admin.post("/users", json={"username": "bob", "password": "tiny-pw", "role": "viewer"})
    assert answer.status_code == 422 and "tiny-pw" not in answer.text
    for body in ({"username": "bob", "password": "s3cret" * 50}, {"username": "bob", "pasword": "s3cret"}):
        answer = api.stranger.post("/auth/login", json=body)
        assert answer.status_code == 422 and "s3cret" not in answer.text
    assert api.admin.patch("/users/viewer", json={"rolle": "admin"}).status_code == 422
    assert api.admin.patch("/users/admin", json={"role": "viewer"}).status_code == 422  # last administrator
