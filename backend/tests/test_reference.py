import pytest

from trusttrace.api.reference import FILE, render


@pytest.mark.skipif(not FILE.parent.exists(), reason="the documents are not in this copy of the project")
def test_the_api_reference_is_current():
    assert FILE.read_text(encoding="utf-8") == render(), "run: python -m trusttrace.api.reference"


def test_roles_come_from_the_login_check():
    rows = {line.split("`")[1]: line.rsplit("|", 2)[1].strip() for line in render().splitlines() if line.startswith("| `")}
    assert rows["GET /health"] == rows["POST /auth/login"] == "everybody"
    assert rows["GET /overview"] == "viewer, analyst, admin" and rows["POST /findings"] == "analyst, admin"
    assert rows["GET /status"] == "admin"
    assert [r for r, who in rows.items() if who == "everybody"] == ["POST /auth/login", "GET /health"]
