"""Make a session on a cloud machine of Claude Code able to work, and say what differs there.

`.claude/settings.json` runs this whenever a session starts, is taken up again, cleared or
compacted: the machine can be a new one each time, and the note has to stay in the context. The
setup itself is `ready.py`'s, which on the PC is a command somebody runs. Anywhere but on a cloud
machine this does nothing, and it never stops a session: a part that failed says so in its line.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

NOTE = """\
This is a cloud session. What differs from one on the owner's PC:
- Push after every commit: an idle machine can be taken away, with everything that was not pushed.
- The agents lie in a private repository, which this machine reads only once it is attached to the
  session. When `fleet: FAILED` stands below, attach `Atomtomate/agents` for reading, with the tool
  `mcp__claude-code-remote__add_repo`, and run `python infra/ready.py fleet`. If that does not
  work, report that the review pass is missing: the coordinator runs it.
- `gh pr`, `gh issue` and `gh project` are refused; `gh api repos/Atomtomate/constellate/...` works.
  Open the draft with `gh api repos/Atomtomate/constellate/pulls -F draft=true -f base=main
  -f head=BRANCH -f title=TITLE -F body=@FILE`, and change its text with
  `gh api -X PATCH repos/Atomtomate/constellate/pulls/NUMBER -F body=@FILE`.
- Mark it ready with `gh api -X POST repos/Atomtomate/constellate/pulls/NUMBER/ccr/ready_for_review`.
  The build then reads its text (`scripts/check_pr.py`). The boards do not work here.
- Postgres, for the API tests' second backend: `service docker start` fails here. Start Docker with
  `(setsid nohup dockerd > /tmp/dockerd.log 2>&1 &)` and, once `docker info` answers, run
  `docker compose up -d --wait`."""


def main() -> None:
    """Print the note, then what `ready.py` did, on a cloud machine only."""
    if os.environ.get("CLAUDE_CODE_REMOTE") != "true":
        return
    print(NOTE, flush=True)
    try:
        # Less than the hook's own limit, past which everything printed here is thrown away.
        subprocess.run([sys.executable, Path(__file__).with_name("ready.py")], timeout=150)
    except subprocess.TimeoutExpired:
        print("Stopped after 150 s, a part is missing: `python infra/ready.py` shows which.")


if __name__ == "__main__":
    main()
