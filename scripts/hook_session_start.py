"""Put the tree and the open work in front of a session before it does anything.

Runs from the `SessionStart` hook in `.claude/settings.json` on a new or cleared session, not a
resume. What it prints becomes the session's context: every worktree and whether it is clean,
the handoffs still open, and `open_work.py --fetch`, the queue the closing step reads. A session
that ended without closing leaves drift; this is where the next session sees it, rather than a
retro weeks later. When `gh` is not there, `open_work.py` runs without `--fetch` and lists the
record half alone. It never fails the start: a script that did not run is one line.

On a cloud machine it first makes the checkout ready to work in, which on the PC is a command
somebody runs, and says what differs there.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import gh_json
import mode

ROOT = Path(__file__).resolve().parent.parent

#: What a session on a cloud machine must do differently; how one is set up is `infra/README.md`'s.
CLOUD = f"""\
This is a cloud session. What differs from one on the owner's PC:
- Push after every commit: an idle machine can be taken away, with everything that was not pushed.
- `gh pr`, `gh issue` and `gh project` are refused; `gh api repos/{gh_json.REPO}/...` works.
  Open the draft with `gh api repos/{gh_json.REPO}/pulls -F draft=true -f base=main
  -f head=BRANCH -f title=TITLE -F body=@FILE`, and give `review_briefs.py` its `--base`.
- Marking ready, merging, the boards and every closing check that asks GitHub are the
  coordinator's, on the PC. End with the pull request's number and what is left for them.
- Postgres, for the API tests' second backend: `docker compose up -d --wait`, after
  `service docker start` when Docker is down."""


def run(*args: str, timeout: int = 60) -> tuple[int, str]:
    """A script's exit code and combined output, or a one-line note when it did not run."""
    try:
        result = subprocess.run(
            [sys.executable, *args], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
        return result.returncode, (result.stdout + result.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, f"{args[0]}: did not run ({exc})"


def main() -> int:
    """Print the digest; exit 0 whatever happened."""
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
        print(CLOUD)
        print(run("infra/ready.py", timeout=150)[1])
    print("Session start — the tree and the open work (scripts/hook_session_start.py):")
    print(
        f"Mode: {mode.read(ROOT)} "
        f"(`git config --worktree {mode.KEY} {mode.ATTENDED}` declares the other)"
    )
    print(run("scripts/worktree_status.py")[1])
    print(run("scripts/record_index.py", "handoffs", "--open")[1])
    code, work = run("scripts/open_work.py", "--fetch", timeout=120)
    if code != 0:
        print("open_work.py --fetch did not run; the record half alone:")
        work = run("scripts/open_work.py")[1]
    print(work)
    return 0


if __name__ == "__main__":
    sys.exit(main())
