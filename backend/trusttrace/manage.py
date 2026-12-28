"""Set-up commands. Run them from the backend folder:

    python -m trusttrace.manage init-env             create .env with random secrets
"""

from __future__ import annotations

import argparse
import sys

from .settings import ENV_FILE, write_env_file


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="TrustTrace set-up")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-env", help="create .env with random secrets")
    parser.parse_args(argv)
    try:
        write_env_file()
    except FileExistsError:
        sys.exit(f"{ENV_FILE} already exists and was left unchanged")
    print(f"Created {ENV_FILE}. Keep it private; Git ignores it.")


if __name__ == "__main__":
    main()
