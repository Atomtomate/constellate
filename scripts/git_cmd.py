"""Run git for the scripts here. One place, since each of these was learned at a price:

- `core.fsmonitor=false`. The system setting on the owner's PC starts a daemon in every repository
  git looks at, and one in a test's throwaway repository hung a push for ten minutes (issue #36).
- `core.quotePath=false`. Without it a name such as `api/müller.json` comes in quotes and with
  escapes, and then begins with no folder and ends in no ending that a check looks for.
- Not the repository a hook was started for. Git names it in the environment, and a git command
  that inherits that answers about the repository being committed to, wherever it is asked. The
  other `GIT_*` stay: through them a cloud machine is told how to reach GitHub.
"""

import os
import subprocess
import sys
from pathlib import Path

HOOKS_REPOSITORY = {
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_PREFIX",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
}


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Git's answer and its exit status, for a caller to whom a refusal is an answer."""
    return subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-c", "core.quotePath=false", *args],
        cwd=cwd,
        env={name: value for name, value in os.environ.items() if name not in HOOKS_REPOSITORY},
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def out(*args: str, cwd: Path | None = None) -> str:
    """What git prints; its own message, and the end, when it cannot answer."""
    done = run(*args, cwd=cwd)
    if done.returncode:
        sys.exit(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.rstrip()
