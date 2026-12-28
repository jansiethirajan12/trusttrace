from fastapi.testclient import TestClient

from trusttrace.auth.accounts import create_account
from trusttrace.auth.secrets import make_token
from trusttrace.settings import Settings

PASSWORD = "correct horse battery"
SECRET = "test-secret-" * 4


class Api:
    """The app plus one ready-made login per role: api.viewer, api.analyst, api.admin, and api.stranger without one."""

    def __init__(self, url: str):
        from trusttrace.api.app import create_app

        settings = Settings(url, SECRET)
        self.app = create_app(settings)
        self.db = self.app.state.db
        with self.db.begin() as conn:
            for role in ("viewer", "analyst", "admin"):
                create_account(conn, role, PASSWORD, role, by="test")
        self.stranger = TestClient(self.app)
        self.viewer, self.analyst, self.admin = (
            TestClient(self.app, headers={"Authorization": f"Bearer {make_token(r, 1, settings)}"})
            for r in ("viewer", "analyst", "admin"))
