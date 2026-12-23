"""Remove a finished worktree: `python scripts/remove_worktree.py <path>`.

Git removes no worktree that holds the fleet's submodule without `--force`, and with it deletes
whatever is there without a word. So this looks first, at what exists nowhere else: files in no
commit, ignored ones such as `api/.env` that no command makes again, and commits on no branch.
"""

import subprocess
import sys
from pathlib import Path

#: Ignored, and made again by `infra/ready.py`, a build or a run.
MADE_AGAIN = {"node_modules", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".work", "dist"}


def git(*args: str) -> str:
    """What git answers; its own message, and the end, when it cannot."""
    done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        sys.exit(done.stderr.strip())
    return done.stdout.strip()


def held(path: str) -> str | None:
    """What would be lost with this worktree, or None."""
    for line in git("-C", path, "status", "--porcelain", "--ignored").splitlines():
        name = Path(line[2:].strip().strip('"'))
        if name.name not in MADE_AGAIN and not name.name.endswith((".egg-info", ".tsbuildinfo")):
            return f"{name} is in no commit"
    if not git("-C", path, "for-each-ref", "--contains", "HEAD", "refs/heads", "refs/remotes"):
        return "its last commit is on no branch"
    fleet = Path(path, ".claude/agents")
    if (fleet / ".git").exists():
        if git("-C", str(fleet), "log", "--format=%h", "HEAD", "--branches", "--not", "--remotes"):
            return "a commit in .claude/agents is not pushed"
    return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if why := held(sys.argv[1]):
        sys.exit(f"kept: {why}")
    git("worktree", "remove", "--force", sys.argv[1])
    print("removed")
