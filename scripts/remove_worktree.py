"""Remove a finished worktree: `python scripts/remove_worktree.py <path>`.

Git removes no worktree that holds the fleet's submodule without `--force`, and with it deletes
whatever is there without a word. So this looks first, at what exists nowhere else: files in no
commit, ignored ones such as `api/.env` that no command makes again, and commits on no branch.
`.work/` goes: what matters in it is in the pull request by then.
"""

import sys
from pathlib import Path

import git_cmd

#: Ignored, and made again by `infra/ready.py`, a build or a run.
MADE_AGAIN = {
    "node_modules", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".work", "dist",
}


def held(path: str) -> str | None:
    """What would be lost with this worktree, or None."""
    status = ("status", "--porcelain", "--ignored", "--untracked-files=normal")
    for line in git_cmd.out("-C", path, *status).splitlines():
        name = Path(line[2:].strip().strip('"'))
        if name.name not in MADE_AGAIN and not name.name.endswith((".egg-info", ".tsbuildinfo")):
            return f"{name} is in no commit"
    on = ("for-each-ref", "--contains", "HEAD", "refs/heads", "refs/remotes")
    if not git_cmd.out("-C", path, *on):
        return "its last commit is on no branch"
    fleet = Path(path, ".claude/agents")
    if (fleet / ".git").exists():
        # `--reflog` finds a stash, and a commit that was left behind on no branch.
        ours = ("--reflog", "HEAD", "--branches", "--not", "--remotes")
        if git_cmd.out("-C", str(fleet), "log", "--format=%h", *ours):
            return "a commit or a stash in .claude/agents is not pushed"
    return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if why := held(sys.argv[1]):
        sys.exit(f"kept: {why}")
    git_cmd.out("worktree", "remove", "--force", sys.argv[1])
    print("removed")
