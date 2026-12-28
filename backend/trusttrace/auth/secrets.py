"""Password hashing and login tokens."""

from __future__ import annotations

import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta

import jwt

from ..settings import Settings

# scrypt is deliberately slow and memory-hungry, so guessing passwords from a stolen database is expensive
N, R, P = 2**15, 8, 3
ALGORITHM, ISSUER = "HS256", "trusttrace"


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=256 * n * r, dklen=32)


def hash_password(password: str) -> str:
    salt = os.urandom(16)  # a different salt each time: equal passwords get different hashes
    return f"scrypt${N}${R}${P}${salt.hex()}${_scrypt(password, salt, N, R, P).hex()}"


def check_password(password: str, stored: str) -> bool:
    _, n, r, p, salt, expected = stored.split("$")
    actual = _scrypt(password, bytes.fromhex(salt), int(n), int(r), int(p))
    return hmac.compare_digest(actual, bytes.fromhex(expected))  # takes equally long wherever the difference is


def make_token(username: str, version: int, settings: Settings) -> str:
    """A signed note saying who logged in. Anyone can read it, but only the server can make a valid one.
    It holds no role: that is read from the database every time, so a role change works at once."""
    now = datetime.now(UTC)
    return jwt.encode({"sub": username, "ver": version, "iss": ISSUER, "iat": now,
                       "exp": now + timedelta(minutes=settings.token_minutes)}, settings.jwt_secret, ALGORITHM)


def read_token(token: str, settings: Settings) -> tuple[str, int] | None:
    try:
        # The accepted algorithm is fixed here. Trusting the token's own header would allow forged tokens
        claims = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM], issuer=ISSUER,
                            options={"require": ["sub", "ver", "iss", "exp"]})
    except jwt.InvalidTokenError:
        return None
    return claims["sub"], claims["ver"]
