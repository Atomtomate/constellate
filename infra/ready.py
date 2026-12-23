"""Make this checkout ready to work in: git hooks, agent fleet, API environment, web packages.

    python infra/ready.py          # everything, in a new worktree or a new clone
    python infra/ready.py api      # only the parts named

A part that already is what the repository asks for is left alone, so running it again after a
pull costs a second and installs only what changed. The two installs run side by side. It writes
in this checkout only. A part that fails does not stop the others; the command then ends 1.

Stdlib only, on whatever `python` a machine has: the API needs a version of its own, which
`_interpreter` looks up rather than assuming this one is it.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: The Python the API's environment is made with; `api/pyproject.toml` asks for it.
PYTHON = "3.13"

#: Written into an installed folder: the digest of the file it was installed from.
STAMP = ".constellate-ready"


class PartFailedError(Exception):
    """A part could not be made ready; the message is the end of what its command said."""


def _run(args: list[str], cwd: Path) -> None:
    """Run one command quietly, and raise with the end of its output when it fails."""
    try:
        done = subprocess.run(
            args,
            cwd=cwd,
            # Nobody is there to answer: a command that would ask for a password fails instead.
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError:
        raise PartFailedError(f"{args[0]} is not installed") from None
    if done.returncode:
        said = done.stdout.strip().splitlines()[-15:]
        raise PartFailedError("\n".join(said) or f"{args[0]} ended {done.returncode}")


def _digest(source: Path) -> str:
    """What an install is compared by: the file that lists it, line endings aside."""
    return hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _current(folder: Path, source: Path) -> bool:
    """Was `folder` installed from `source` as it reads now?"""
    stamp = folder / STAMP
    return stamp.is_file() and stamp.read_text(encoding="ascii") == _digest(source)


def _interpreter() -> list[str]:
    """The command that starts the API's Python version on this machine."""
    if os.name == "nt":
        return ["py", f"-{PYTHON}"]
    return [f"python{PYTHON}"]


def hooks(root: Path) -> str:
    """Switch the repository's git hooks on, unless git already points at them.

    The desktop app writes the main checkout's absolute path into the worktrees it makes; that
    serves as well as the relative form, so it stays.
    """
    asked = subprocess.run(
        ["git", "config", "core.hooksPath"], cwd=root, capture_output=True, text=True
    ).stdout.strip()
    if (root / asked).name == ".githooks" and (root / asked).is_dir():
        return "already on"
    _run(["git", "config", "core.hooksPath", ".githooks"], root)
    return "switched on"


def fleet(root: Path) -> str:
    """Fetch the agent fleet when its folder is empty.

    One that has content is left as it is: moving it is `.githooks/post-checkout`'s.
    """
    if (root / ".claude" / "agents" / "CLAUDE.md").is_file():
        return "already there"
    _run(["git", "submodule", "update", "--init", ".claude/agents"], root)
    return "fetched"


def api(root: Path) -> str:
    """Make `api/.venv` and install the package with its development tools into it."""
    source, venv = root / "api" / "pyproject.toml", root / "api" / ".venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.is_file() and _current(venv, source):
        return "already installed"
    if not python.is_file():
        _run([*_interpreter(), "-m", "venv", str(venv)], root)
    pip = [str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    _run([*pip, "-e", ".[dev]"], root / "api")
    (venv / STAMP).write_text(_digest(source), encoding="ascii")
    return "installed"


def web(root: Path) -> str:
    """Install the web client's packages exactly as its lock file lists them."""
    source, modules = root / "web" / "package-lock.json", root / "web" / "node_modules"
    if _current(modules, source):
        return "already installed"
    npm = shutil.which("npm") or "npm"  # `npm.cmd` on Windows, which only a search finds
    _run([npm, "ci", "--no-audit", "--no-fund", "--prefer-offline"], root / "web")
    (modules / STAMP).write_text(_digest(source), encoding="ascii")
    return "installed"


PARTS = {"hooks": hooks, "fleet": fleet, "api": api, "web": web}


def _make(name: str) -> bool:
    """Make one part ready and say so in a line; False when it failed."""
    start = time.monotonic()
    try:
        said = PARTS[name](ROOT)
    except PartFailedError as why:
        print(f"{name}: FAILED\n{textwrap.indent(str(why), '    ')}", flush=True)
        return False
    print(f"{name}: {said} ({time.monotonic() - start:.0f} s)", flush=True)
    return True


def main(argv: list[str] | None = None) -> int:
    """Make the parts asked for ready, all of them when none is named."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("parts", nargs="*", metavar="part", help=", ".join(PARTS))
    wanted = parser.parse_args(argv).parts or list(PARTS)
    if unknown := sorted(set(wanted) - set(PARTS)):
        parser.error(f"no such part: {', '.join(unknown)}")
    with ThreadPoolExecutor() as pool:
        # The git parts both write `.git/config`, so they take turns; the installs share nothing.
        installs = [pool.submit(_make, name) for name in wanted if name in ("api", "web")]
        made = [_make(name) for name in wanted if name in ("hooks", "fleet")]
        made += [install.result() for install in installs]
    return 0 if all(made) else 1


if __name__ == "__main__":
    sys.exit(main())
