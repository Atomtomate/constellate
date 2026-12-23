"""Manage sign-in sessions and make the password hash: ``python -m constellate.sessions``.

The owner's way to list and revoke sessions (ADR-0004) and to produce the string
``CONSTELLATE_PASSWORD_HASH`` holds. It prints session ids and dates, never a token or the
hash of one.
"""

import argparse
import datetime as dt
import getpass
import sys
import uuid
from collections.abc import Sequence

from constellate.db import SessionLocal
from constellate.services import auth


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m constellate.sessions")
    verbs = parser.add_subparsers(dest="verb", required=True)
    verbs.add_parser("list", help="show every stored session")
    revoke = verbs.add_parser("revoke", help="end one session")
    revoke.add_argument("id", type=uuid.UUID)
    verbs.add_parser("revoke-all", help="end every session")
    verbs.add_parser("delete-expired", help="remove sessions already expired")
    verbs.add_parser("hash-password", help="print the hash of a typed or piped-in password")
    return parser


def _piped_password() -> str:
    """Read one line as UTF-8, what the browser sends at sign-in, or raise ``ValueError``.

    A shell can change the password on its way here, and its hash would then never match. Windows
    PowerShell pipes a letter outside ASCII as ``?`` and ``cmd``'s ``echo x | ...`` adds a space, so
    both are refused, at the price of a password that really holds one. A leading BOM is dropped.
    """
    print("Reading the password from standard input.", file=sys.stderr)
    try:
        password = sys.stdin.buffer.readline().decode("utf-8-sig").rstrip("\r\n")
    except UnicodeDecodeError:
        # from None: a decoding error quotes the bytes it could not read.
        raise ValueError("the piped password is not UTF-8; type it at the prompt") from None
    if "?" in password or password != password.strip():
        raise ValueError(
            "a piped password with a ? or a space at either end may not be the one you meant; "
            "type it at the prompt"
        )
    return password


def _hash_password() -> int:
    try:
        if sys.stdin.isatty():
            password = getpass.getpass("Password: ")
            if password != getpass.getpass("Again: "):
                print("The passwords differ.", file=sys.stderr)
                return 1
            print(f"Read {len(password)} character(s).", file=sys.stderr)
        else:
            password = _piped_password()
        print(auth.hash_password(password))
    except ValueError as exc:
        print(f"Refused: {exc}.", file=sys.stderr)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run one verb; returns the exit status (1 for an id that names no session)."""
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
