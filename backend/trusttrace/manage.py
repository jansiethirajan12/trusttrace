"""Set-up commands. Run them from the backend folder:

    python -m trusttrace.manage init-env             create .env with random secrets
    python -m trusttrace.manage migrate              create or update the database tables
    python -m trusttrace.manage setup                migrate, then store the company and the bank if they are missing
    python -m trusttrace.manage seed [--seed 7]      store the synthetic company (add --label NAME to store it again)
    python -m trusttrace.manage seed --as-of 2026-09-01    also store how the records looked on an earlier day
    python -m trusttrace.manage seed-bank            store the fictional Halden Bank, if it is not there yet
    python -m trusttrace.manage add-member ORGANISATION NAME [--person human:SOMEBODY]   let a login see an organisation
    python -m trusttrace.manage check-records        was any stored source record altered?
    python -m trusttrace.manage check-package FILE   was an exported JSON package altered? Needs no database
    python -m trusttrace.manage create-user NAME --role admin
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from datetime import date
from pathlib import Path

import sqlalchemy as sa

from .auth.accounts import ROLES, AccountError, create_account
from .db.companies import check_snapshots, list_snapshots
from .db.engine import connect, migrate
from .governance.access.store import add_member
from .governance.bank import ID as BANK
from .governance.bank import add_access, add_controls, add_risks, seed_bank
from .governance.store import Conflict, Unknown, organisations
from .ledger.package import check_package
from .seeding import SeedError, seed
from .settings import ENV_FILE, SettingsError, load_settings, write_env_file


def setup(engine: sa.Engine) -> str:
    """Safe to run at every start: what is there already stays as it is."""
    migrate(engine)
    with engine.connect() as conn:
        stored = list_snapshots(conn)
    done = [] if stored else [seed(engine, 7)]
    return "\n".join([*done, *add_bank(engine)]) or "Database is ready"


def add_bank(engine: sa.Engine) -> list[str]:
    """Leaves a bank that is already there as it is, because people may have worked with it. Adds only parts that are new."""
    with engine.begin() as conn:
        if not any(o.id == BANK for o in organisations(conn)):
            return [seed_bank(conn)]
        return [f"Added to Halden Bank: {new}" for new in (add_access(conn), add_risks(conn), add_controls(conn)) if new]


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
    commands.add_parser("setup", help="migrate, and store the synthetic company and bank if they are missing")
    commands.add_parser("seed-bank", help="store the fictional bank if it is not there yet")
    company = commands.add_parser("seed", help="store the synthetic company")
    company.add_argument("--seed", type=int, default=7)
    company.add_argument("--label", help="name of this snapshot; the API shows the latest state of the company")
    company.add_argument("--as-of", type=date.fromisoformat, metavar="YYYY-MM-DD",
                         help="store only what was on record at the end of that day")
    commands.add_parser("check-records", help="compare every stored company with its hash")
    package = commands.add_parser("check-package", help="check an exported JSON package")
    package.add_argument("file", type=Path)
    user = commands.add_parser("create-user", help="add a login; asks for the password")
    user.add_argument("username")
    user.add_argument("--role", choices=list(ROLES), default="viewer")
    member = commands.add_parser("add-member", help="let a login see an organisation that is not fictional")
    member.add_argument("organisation")
    member.add_argument("username")
    member.add_argument("--person", help="as whom it acts there; without it, it can only look")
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
        elif opts.command == "seed-bank":
            print("\n".join(add_bank(engine)) or "Halden Bank is already stored, and was left as it is")
        elif opts.command == "add-member":
            with engine.begin() as conn:
                add_member(conn, opts.organisation, opts.username, opts.person)
            print(f"{opts.username} now belongs to {opts.organisation}")
        elif opts.command == "check-records":
            with engine.connect() as conn:
                checks = check_snapshots(conn)
            print("\n".join(f"{c.label}: {c.message}" for c in checks) or "Nothing is stored yet")
            if any(c.intact is False for c in checks):
                sys.exit("ALTERED: do not rely on anything calculated from this data")
        elif opts.command == "seed":
            print(seed(engine, opts.seed, opts.label, opts.as_of))
        else:
            print(add_user(engine, opts.username, opts.role))
    except (SettingsError, AccountError, SeedError, Unknown, Conflict) as e:
        sys.exit(str(e))
    except sa.exc.IntegrityError:
        sys.exit("Nothing changed: that is already stored")
    except sa.exc.OperationalError:
        sys.exit("Cannot reach the database, or its tables are missing. Is it running, and did you run migrate?")
    except sa.exc.ProgrammingError:
        sys.exit("The tables are missing. Run: python -m trusttrace.manage migrate")


if __name__ == "__main__":
    main()
