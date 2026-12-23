"""Make this checkout ready to work in: git hooks, agent fleet, API environment, web packages.

    python infra/ready.py          # everything, in a new worktree or a new clone
    python infra/ready.py api      # only the parts named

A part that already is what the repository asks for is left alone, so running it again after a
pull costs seconds and installs only what changed. The two installs run side by side. It changes
nothing outside this repository, except that `uv` may fetch a Python. A part that fails does not
stop the others; the command then ends 1.

Stdlib only, on whatever `python` a machine has: the API needs a version of its own, which
`_interpreter` looks up rather than assuming this one is it.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Written into an installed folder: the digest of the file it was installed from.
STAMP = ".constellate-ready"


class PartFailedError(Exception):
    """A part could not be made ready; the message is the end of what its command said."""


def _run(args: list[str], cwd: Path) -> str:
    """Run one command and return what it said; raise with the end of that when it fails."""
    try:
        done = subprocess.run(
            args,
            cwd=cwd,
            # Nobody is there to answer: a command that would ask for a password fails instead.
            stdin=subprocess.DEVNULL,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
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
    return done.stdout


def _digest(source: Path) -> str:
    """What an install is compared by: the file that lists it, line endings aside."""
    return hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _current(folder: Path, source: Path) -> bool:
    """Was `folder` installed from `source` as it reads now?"""
    stamp = folder / STAMP
    return stamp.is_file() and stamp.read_text(encoding="ascii") == _digest(source)


def _interpreter(source: Path) -> list[str]:
    """The command that starts the Python version `api/pyproject.toml` asks for.

    `uv` fetches that version on a machine that has only the tool, as a cloud machine does.
    """
    asked = re.search(r'requires-python = ">=([\d.]+)"', source.read_text(encoding="utf-8"))[1]
    if os.name == "nt":
        return ["py", f"-{asked}"]
    if shutil.which(f"python{asked}") or not shutil.which("uv"):
        return [f"python{asked}"]
    return ["uv", "run", "--no-project", "--python", asked, "python"]


def hooks(root: Path) -> str:
    """Switch the repository's git hooks on, whatever git was told about hooks before.

    At the worktree's own level, because that one wins: `git worktree add` copies a path of the
    main checkout's into it. Git has that level only once the extension is on.
    """
    _run(["git", "config", "extensions.worktreeConfig", "true"], root)
    _run(["git", "config", "--worktree", "core.hooksPath", ".githooks"], root)
    return "on"


def fleet(root: Path) -> str:
    """Bring the agent fleet to the commit this checkout records.

    `.githooks/post-checkout` does it, as in every new worktree; a pull does not start that hook.
    It never fails, so git is asked again afterwards.
    """
    ask = ["git", "submodule", "status", ".claude/agents"]  # ` ` there, `-` empty, `+` elsewhere
    if _run(ask, root).startswith(" "):
        return "already there"
    said = _run(["git", "-c", "core.hooksPath=.githooks", "hook", "run", "post-checkout"], root)
    state = _run(ask, root)
    if not state.startswith(" "):
        raise PartFailedError(said.strip() or state.strip())
    return "fetched"


def api(root: Path) -> str:
    """Make `api/.venv` and install the package with its development tools into it."""
    source, venv = root / "api" / "pyproject.toml", root / "api" / ".venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if _current(venv, source):
        return "already installed"
    # pip comes last: an environment without it was cut short, and is made again.
    if not python.with_stem("pip").is_file():
        _run([*_interpreter(source), "-m", "venv", str(venv)], root)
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
