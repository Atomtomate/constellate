"""Write the log to one plain file: ``python -m constellate.export <path>``.

The copy that depends on neither service nor this database (``docs/00``: the whole log can be
exported at any time), and the only one meant to outlive the database backups. The format is
``services/export.py``'s docstring. It refuses a path that exists, because a run against the
wrong database must not replace the long-lived copy, and writes beside the path first, renaming
when complete, so an interrupted run never leaves something that looks whole.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from constellate.db import SessionLocal
from constellate.logging_config import configure_logging
from constellate.services.export import exported_events


def main(argv: Sequence[str] | None = None) -> int:
    """Write every exportable event to the path; returns 1 if it could not."""
    configure_logging()
    parser = argparse.ArgumentParser(
        prog="python -m constellate.export",
        description=(
            "Write the log's own records and the events they resolve to one plain file. "
            "Plays known only from Last.fm or the poller are left out until an export covers "
            "them."
        ),
    )
    parser.add_argument("path", type=Path, help="the file to create; it must not exist")
    path = parser.parse_args(argv).path
    if path.exists():
        print("That path exists; it is not replaced.", file=sys.stderr)
        return 1
    if not path.parent.is_dir():
        print("No such folder.", file=sys.stderr)
        return 1
    partial = path.with_name(path.name + ".part")
    written = 0
    try:
        with SessionLocal() as session, partial.open("w", encoding="utf-8", newline="\n") as out:
            for event in exported_events(session):
                out.write(json.dumps(event, ensure_ascii=False) + "\n")
                written += 1
        partial.rename(path)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    print(f"Wrote {written} plays to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
