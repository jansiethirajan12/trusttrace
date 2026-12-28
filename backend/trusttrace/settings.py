"""Settings that differ between computers, and secrets. They come from environment variables or .env, never from code.

config.py is different: it holds the scoring weights, which are not secret and should be the same everywhere.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
MIN_SECRET = 32


class SettingsError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    # repr=False keeps secrets out of logs and error messages
    database_url: str = field(repr=False)
    jwt_secret: str = field(repr=False)
    token_minutes: int = 60

    def __post_init__(self) -> None:
        if len(self.jwt_secret) < MIN_SECRET:
            raise SettingsError(f"TRUSTTRACE_JWT_SECRET must have at least {MIN_SECRET} characters")
        if not 1 <= self.token_minutes <= 24 * 60:
            raise SettingsError("TRUSTTRACE_TOKEN_MINUTES must be between 1 and 1440")


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    if env is None:
        load_dotenv(ENV_FILE)  # real environment variables win over the file
        env = os.environ
    missing = [k for k in ("TRUSTTRACE_DATABASE_URL", "TRUSTTRACE_JWT_SECRET") if not env.get(k)]
    if missing:
        raise SettingsError(f"missing {', '.join(missing)}. Run: python -m trusttrace.manage init-env")
    try:
        minutes = int(env.get("TRUSTTRACE_TOKEN_MINUTES") or 60)
    except ValueError:
        raise SettingsError("TRUSTTRACE_TOKEN_MINUTES must be a whole number") from None
    return Settings(env["TRUSTTRACE_DATABASE_URL"], env["TRUSTTRACE_JWT_SECRET"], minutes)


def write_env_file(path: Path = ENV_FILE) -> None:
    """Create .env with fresh random secrets. Mode "x" refuses to replace an existing file."""
    password = secrets.token_urlsafe(24)
    with open(path, "x", encoding="utf-8", newline="\n") as f:
        f.write(f"POSTGRES_PASSWORD={password}\n"
                f"TRUSTTRACE_DATABASE_URL=postgresql+psycopg://trusttrace:{password}@127.0.0.1:5432/trusttrace\n"
                f"TRUSTTRACE_JWT_SECRET={secrets.token_urlsafe(48)}\n"
                "TRUSTTRACE_TOKEN_MINUTES=60\n")
