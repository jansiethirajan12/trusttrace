import pytest

from trusttrace.settings import Settings, SettingsError, load_settings, write_env_file

GOOD = {"TRUSTTRACE_DATABASE_URL": "sqlite://", "TRUSTTRACE_JWT_SECRET": "x" * 32}


def test_missing_secret_is_refused():
    with pytest.raises(SettingsError, match="TRUSTTRACE_JWT_SECRET"):
        load_settings({"TRUSTTRACE_DATABASE_URL": "sqlite://"})


def test_short_secret_is_refused():
    with pytest.raises(SettingsError, match="at least 32"):
        load_settings({**GOOD, "TRUSTTRACE_JWT_SECRET": "short"})


@pytest.mark.parametrize("minutes", ["0", "9999", "soon"])
def test_bad_token_lifetime_is_refused(minutes):
    with pytest.raises(SettingsError):
        load_settings({**GOOD, "TRUSTTRACE_TOKEN_MINUTES": minutes})


def test_secrets_never_appear_when_settings_are_printed():
    text = repr(Settings("postgresql://user:dbpass@host/db", "j" * 40))
    assert "dbpass" not in text and "jjj" not in text


def test_env_file_is_random_usable_and_never_replaced(tmp_path):
    one, two = tmp_path / "one", tmp_path / "two"
    write_env_file(one)
    write_env_file(two)
    assert one.read_text() != two.read_text()
    load_settings(dict(line.split("=", 1) for line in one.read_text().splitlines()))
    before = one.read_text()
    with pytest.raises(FileExistsError):
        write_env_file(one)
    assert one.read_text() == before
