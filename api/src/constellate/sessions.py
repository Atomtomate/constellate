"""Manage sign-in sessions and make the password hash: ``python -m constellate.sessions``.

The owner's way to list and revoke sessions (ADR-0004) and to produce the string
``CONSTELLATE_PASSWORD_HASH`` holds. It prints session ids and dates, never a token or the
hash of one.
"""

import argparse
import datetime as dt
import getpass
import logging
import sys
import uuid
from collections.abc import Sequence

from constellate.db import SessionLocal
from constellate.logging_config import configure_logging
from constellate.services import auth

logger = logging.getLogger("constellate.sessions")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m constellate.sessions")
    verbs = parser.add_subparsers(dest="verb", required=True)
    verbs.add_parser("list", help="show every stored session")
    revoke = verbs.add_parser("revoke", help="end one session")
    revoke.add_argument("id", type=uuid.UUID)
    verbs.add_parser("revoke-all", help="end every session")
    verbs.add_parser("delete-expired", help="remove sessions already expired")
    verbs.add_parser("hash-password", help="prompt for the password and print its hash")
    return parser


def _hash_password() -> int:
    password = getpass.getpass("Password: ")
    if not password or password != getpass.getpass("Again: "):
        print("The passwords are empty or differ.", file=sys.stderr)
        return 1
    print(auth.hash_password(password))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run one verb; returns the exit status (1 for an id that names no session)."""
    configure_logging()
    args = _parser().parse_args(argv)
    if args.verb == "hash-password":
        return _hash_password()
    with SessionLocal() as s:
        now = dt.datetime.now(dt.UTC)
        if args.verb == "list":
            for row in auth.list_sessions(s):
                state = "expired" if row.expires_at <= now else "live"
                print(
                    f"{row.id}  created {row.created_at:%Y-%m-%d %H:%M}  "
                    f"expires {row.expires_at:%Y-%m-%d %H:%M}  {state}"
                )
        elif args.verb == "revoke":
            if not auth.revoke_session(s, args.id):
                print(f"No session {args.id}.", file=sys.stderr)
                return 1
            print(f"Revoked {args.id}.")
        elif args.verb == "revoke-all":
            print(f"Revoked {auth.revoke_all_sessions(s)} session(s).")
        else:
            print(f"Deleted {auth.delete_expired_sessions(s, now=now)} expired session(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
