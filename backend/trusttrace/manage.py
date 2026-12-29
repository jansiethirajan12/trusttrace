"""Set-up commands. Run them from the backend folder:

    python -m trusttrace.manage init-env             create .env with random secrets
    python -m trusttrace.manage migrate              create or update the database tables
    python -m trusttrace.manage setup                migrate, then store the company if there is none yet
    python -m trusttrace.manage seed [--seed 7]      store the synthetic company (add --label NAME to store it again)
    python -m trusttrace.manage seed --as-of 2026-09-01    also store how the records looked on an earlier day
    python -m trusttrace.manage check-package FILE   was an exported JSON package altered? Needs no database
    python -m trusttrace.manage create-user NAME --role admin
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from datetime import UTC, date, datetime, time
from pathlib import Path

import sqlalchemy as sa

from .auth.accounts import ROLES, AccountError, create_account
from .db.companies import list_snapshots, save_world
from .db.engine import connect, migrate
from .ledger.package import check_package
from .research.datasets import as_of
from .settings import ENV_FILE, SettingsError, load_settings, write_env_file
from .synth.generator import generate


class SeedError(ValueError):
    pass


def seed(engine: sa.Engine, number: int, label: str | None = None, day: date | None = None) -> str:
    world, _ = generate(number)  # the ground truth is dropped here on purpose: it must never reach the database
    label = label or f"halden-freight-seed-{number}" + (f"-{day}" if day else "")
    if day:
        end = datetime.combine(day, time.max, UTC)
        first = min(e.ts for e in world.events)
        if not first <= end < world.now:
            raise SeedError(f"--as-of must be from {first:%Y-%m-%d} up to the day before {world.now:%Y-%m-%d}")
        world = as_of(world, end)
    with engine.begin() as conn:
        save_world(conn, world, label)
    return f"Stored {label}: {len(world.nodes)} registered items, {len(world.events)} events"


def setup(engine: sa.Engine) -> str:
    """Safe to run at every start: what is there already stays as it is."""
    migrate(engine)
    with engine.connect() as conn:
        stored = list_snapshots(conn)
    return "Database is ready" if stored else seed(engine, 7)


def add_user(engine: sa.Engine, username: str, role: str) -> str:
    # Asked for, not passed as an argument: arguments stay readable in the terminal's history
    password = getpass.getpass(f"Password for {username} (at least 12 characters): ")
    if password != getpass.getpass("Again: "):
        raise AccountError("the two passwords differ")
    with engine.begin() as conn:
        create_account(conn, username, password, role, by="command line")
    return f"Created {username} with role {role}"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="TrustTrace set-up")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-env", help="create .env with random secrets")
    commands.add_parser("migrate", help="create or update the database tables")
    commands.add_parser("setup", help="migrate, and store the synthetic company if there is none yet")
    company = commands.add_parser("seed", help="store the synthetic company")
    company.add_argument("--seed", type=int, default=7)
    company.add_argument("--label", help="name of this snapshot; the API shows the latest state of the company")
    company.add_argument("--as-of", type=date.fromisoformat, metavar="YYYY-MM-DD",
                         help="store only what was on record at the end of that day")
    package = commands.add_parser("check-package", help="check an exported JSON package")
    package.add_argument("file", type=Path)
    user = commands.add_parser("create-user", help="add a login; asks for the password")
    user.add_argument("username")
    user.add_argument("--role", choices=list(ROLES), default="viewer")
    opts = parser.parse_args(argv)

    if opts.command == "init-env":
        try:
            write_env_file()
        except FileExistsError:
            sys.exit(f"{ENV_FILE} already exists and was left unchanged")
        print(f"Created {ENV_FILE}. Keep it private; Git ignores it.")
        return
    if opts.command == "check-package":
        try:
            ok, message = check_package(json.loads(opts.file.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            sys.exit(f"Cannot read {opts.file}: {e}")
        if not ok:
            sys.exit(message)
        print(message)
        return
    try:
        engine = connect(load_settings().database_url)
        if opts.command == "migrate":
            migrate(engine)
            print("Database tables are up to date")
        elif opts.command == "setup":
            print(setup(engine))
        elif opts.command == "seed":
            print(seed(engine, opts.seed, opts.label, opts.as_of))
        else:
            print(add_user(engine, opts.username, opts.role))
    except (SettingsError, AccountError, SeedError) as e:
        sys.exit(str(e))
    except sa.exc.IntegrityError:
        sys.exit("Nothing changed: that is already stored")
    except sa.exc.OperationalError:
        sys.exit("Cannot reach the database, or its tables are missing. Is it running, and did you run migrate?")
    except sa.exc.ProgrammingError:
        sys.exit("The tables are missing. Run: python -m trusttrace.manage migrate")


if __name__ == "__main__":
    main()
