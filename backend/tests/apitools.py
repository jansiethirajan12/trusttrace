from datetime import UTC, datetime

import sqlalchemy as sa
from fastapi.testclient import TestClient

from trusttrace.auth.secrets import hash_password, make_token
from trusttrace.db.tables import users
from trusttrace.settings import Settings

PASSWORD = "correct horse battery"
SECRET = "test-secret-" * 4
HASHED = hash_password(PASSWORD)  # slow on purpose, so it is done once and shared


class Api:
    """The app plus one ready-made login per role: api.viewer, api.analyst, api.admin, and api.stranger without one."""

    def __init__(self, url: str):
        from trusttrace.api.app import create_app

        settings = Settings(url, SECRET)
        self.app = create_app(settings)
        self.db = self.app.state.db
        with self.db.begin() as conn:
            conn.execute(sa.insert(users), [
                {"username": role, "password_hash": HASHED, "role": role, "active": True, "token_version": 1,
                 "created_at": datetime.now(UTC)} for role in ("viewer", "analyst", "admin")])
        self.stranger = TestClient(self.app)
        self.viewer, self.analyst, self.admin = (
            TestClient(self.app, headers={"Authorization": f"Bearer {make_token(r, 1, settings)}"})
            for r in ("viewer", "analyst", "admin"))
