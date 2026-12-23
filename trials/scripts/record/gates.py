"""Run the checks a change calls for before CI does: `--staged` the fast ones, `--branch` all."""

import fnmatch
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = "api/.venv/Scripts" if sys.platform == "win32" else "api/.venv/bin"
NPM = "npm.cmd" if sys.platform == "win32" else "npm"
PY = [sys.executable]

#: area: (what triggers it, as in its workflow), then (fast?, folder, command)
AREAS = {
    "documents": (["*.md"], [(True, ".", [*PY, "scripts/check_docs.py"])]),
    "scripts": (
        ["scripts/*", ".githooks/*", ".github/*", "infra/*"],
        [
            (True, ".", [*PY, "-m", "unittest", "discover", "-q", "scripts/tests"]),
            (True, ".", [*PY, "-m", "unittest", "discover", "-q", "infra/tests"]),
        ],
    ),
    "api": (
        ["api/*"],
        [
            (True, "api", [f"{ROOT}/{BIN}/ruff", "check", "."]),
            (True, "api", [f"{ROOT}/{BIN}/ruff", "format", "--check", "."]),
            (False, "api", [f"{ROOT}/{BIN}/python", "-m", "pytest", "-q"]),
            (False, "api", [f"{ROOT}/{BIN}/python", "scripts/export_openapi.py", "--check"]),
        ],
    ),
    "web": (
        ["web/*", "api/openapi.json"],
        [
            (False, "web", [NPM, "run", "check:api-types"]),
            (False, "web", [NPM, "test"]),
            (False, "web", [NPM, "run", "build"]),
        ],
    ),
}


def changed(staged: bool) -> list[str]:
    """The paths of the commit being made, or of everything the branch adds to main."""
    what = ["--cached"] if staged else ["origin/main...HEAD"]
    done = subprocess.run(
        ["git", "diff", "--name-only", *what], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return done.stdout.splitlines()


def due(paths: list[str], staged: bool) -> list[tuple[str, list[str]]]:
    """The folder and command of every check these paths call for."""
    return [
        (folder, command)
        for triggers, checks in AREAS.values()
        if any(fnmatch.fnmatch(p, t) for p in paths for t in triggers)
        for fast, folder, command in checks
        if fast or not staged
    ]


if __name__ == "__main__":
    staged = "--staged" in sys.argv
    failed = 0
    for folder, command in due(changed(staged), staged):
        print("$", *command[-4:], flush=True)
        try:
            failed += bool(subprocess.run(command, cwd=ROOT / folder).returncode)
        except FileNotFoundError:
            print("  not installed here; CI runs it. `python infra/ready.py` installs it.")
    sys.exit(failed)
