"""Remove a finished worktree: `python scripts/remove_worktree.py <path>`.

Git removes no worktree that holds the fleet's submodule without `--force`, and with it deletes
uncommitted work without a word. So this looks first.
"""

import subprocess
import sys


def git(*args: str) -> str:
    """What git answers; its own message, and the end, when it cannot."""
    done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        sys.exit(done.stderr.strip())
    return done.stdout.strip()


def held(path: str) -> str | None:
    """What would be lost with this worktree, or None."""
    if git("-C", path, "status", "--porcelain", "--untracked-files=all"):
        return "it holds work that is in no commit"
    if not git("-C", path, "branch", "--all", "--contains", "HEAD", "--format=%(refname)"):
        return "its commits are on no branch"
    return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if why := held(sys.argv[1]):
        sys.exit(f"kept: {why}")
    git("worktree", "remove", "--force", sys.argv[1])
    print("removed")
