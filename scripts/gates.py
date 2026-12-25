"""Run the checks a change calls for before the build does: `--staged` the fast ones of a commit,
`--branch` all of them, for everything the branch adds to main.

`AREAS` repeats what the workflows under `.github/workflows/` trigger on and run;
`scripts/tests/test_checks.py` fails when the two differ.
"""

import fnmatch
import os
import shutil
import subprocess
import sys
from pathlib import Path

import git_cmd

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / "api/.venv" / ("Scripts" if sys.platform == "win32" else "bin")

#: workflow: (paths that trigger it, folder, what must be installed, [(fast?, command)])
AREAS = {
    "record": (["**"], ".", None, [
        (True, "python scripts/check_docs.py"),
        (True, "python scripts/check_layering.py"),
        (True, "python -m unittest discover scripts/tests"),
    ]),
    "infra": (["infra/**", "compose.yaml", ".github/workflows/**"], ".", None, [
        (True, "python -m unittest discover infra/tests"),
    ]),
    "api": (["api/**"], "api", "api/.venv", [
        (True, "ruff check ."),
        (True, "ruff format --check ."),
        (False, "pytest -q"),
        (False, "python scripts/export_openapi.py --check"),
    ]),
    "core": (["core/**", "infra/stack/**"], "core", None, [
        (False, "./gradlew test"),
    ]),
    "web": (["web/**", "api/openapi.json"], "web", "web/node_modules", [
        (False, "npm run check:api-types"),
        (False, "npm test"),
        (False, "npm run build"),
    ]),
}


def changed(staged: bool) -> list[str]:
    """The paths of the commit being made, or of what the branch adds; all, without a main."""
    for what in [["--cached"]] if staged else [["origin/main...HEAD"], ["main...HEAD"]]:
        done = git_cmd.run("diff", "--name-only", "--no-renames", *what, cwd=ROOT)
        if not done.returncode:
            return done.stdout.splitlines()
    return [trigger for triggers, *_ in AREAS.values() for trigger in triggers]


def due(paths: list[str], staged: bool) -> list[tuple[str, str]]:
    """The area and command of every check these paths call for."""
    return [
        (area, command)
        for area, (triggers, _, _, checks) in AREAS.items()
        if any(fnmatch.fnmatch(path, trigger) for path in paths for trigger in triggers)
        for fast, command in checks
        if fast or not staged
    ]


def program(area: str, tool: str) -> str:
    """The file a check's first word starts: the venv's in the API, `./name` in the area's own
    folder (where Windows finds `name.bat`), and otherwise the one on PATH."""
    folder = ROOT / AREAS[area][1]
    if tool.startswith("./"):
        return shutil.which(tool[2:], path=folder) or tool
    if area == "api":
        return shutil.which(tool, path=VENV) or tool
    return sys.executable if tool == "python" else shutil.which(tool) or tool


def run(area: str, command: str) -> bool:
    """Whether a check passed; one whose tools are not installed here is the build's to run."""
    _, folder, needs, _ = AREAS[area]
    if needs and not (ROOT / needs).exists():
        print(f"  no {needs} here, so the build runs it; `python infra/ready.py` installs it")
        return True
    tool, *rest = command.split()
    tool = program(area, tool)
    env = {**os.environ, "PYTHONUTF8": "1"}
    try:
        return not subprocess.run([tool, *rest], cwd=ROOT / folder, env=env).returncode
    except FileNotFoundError:
        print(f"  {tool} is not installed here, so the build runs it")
        return True


if __name__ == "__main__":
    staged = "--staged" in sys.argv
    failed = []
    for area, command in due(changed(staged), staged):
        print(f"{area}: {command}", flush=True)
        if not run(area, command):
            failed.append(command)
    print(f"FAILED: {'; '.join(failed)}" if failed else "gates: passed")
    sys.exit(bool(failed))
