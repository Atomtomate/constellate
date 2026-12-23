"""Does a pull request that is marked ready say what was reviewed? The build runs this.

A draft passes. A ready one needs a heading with the word "Review" and under it either
"Reviewed at `<commit>`", followed by "Folded at `<commit>`" where findings were fixed, or
"Not run: <why>". Code that changed after the last commit named there was seen by nobody.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

SECTION = re.compile(r"^#+[^\n]*\breview\b[^\n]*\n(.*?)(?=^#|\Z)", re.M | re.S | re.I)
NOT_RUN = re.compile(r"^\W*not run\W+\w", re.M | re.I)
READ = re.compile(r"\b(?:reviewed|folded) at\W+([0-9a-f]{7,40})\b", re.I)


def git(*args: str) -> subprocess.CompletedProcess[str]:
    """Run git where the check runs."""
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")


def unseen(commit: str, base: str, head: str) -> list[str] | None:
    """The branch's own files, Markdown aside, that changed after a commit; None if not its own.

    What a merge of the base brought in was reviewed there, so it does not count.
    """
    if git("merge-base", "--is-ancestor", commit, head).returncode:
        return None
    since = git("diff", "--name-only", commit, head).stdout.splitlines()
    own = git("diff", "--name-only", f"{base}...{head}").stdout.splitlines()
    return [name for name in since if name in own and not name.endswith(".md")]


def problem(body: str, base: str, head: str) -> str | None:
    """Why a ready pull request with this text may not be merged, or None."""
    section = SECTION.search(body.replace("\r\n", "\n"))
    if not section:
        return "its text has no section on the review"
    if NOT_RUN.search(section[1]):
        return None
    commits = READ.findall(section[1])
    if not commits:
        return "its review section names no commit: 'Reviewed at `<commit>`', or 'Not run: <why>'"
    files = unseen(commits[-1], base, head)
    if files is None:
        return f"{commits[-1]}, which its review names, is no commit of this branch"
    if files:
        return f"changed after {commits[-1]}, so not reviewed: {', '.join(files[:5])}"
    return None


if __name__ == "__main__":
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))
    pr = event.get("pull_request")
    if not pr or pr["draft"]:
        print("pull request: a draft, or none, so nothing to say yet")
        sys.exit(0)
    why = problem(pr["body"] or "", f"origin/{pr['base']['ref']}", pr["head"]["sha"])
    print(f"pull request: {why or 'says what was reviewed'}")
    sys.exit(bool(why))
