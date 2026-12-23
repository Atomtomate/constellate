"""May a pull request that is marked ready be merged, going by its text? The build runs this.

A draft passes. A ready one goes into `main`, waits on no open pull request ("merge after #N"), and
has a heading "Review". Under it stands "Reviewed at `<commit>`", with "Folded at `<commit>`" where
findings were fixed: code that changed after the last commit named there was seen by nobody. Or the
section opens "Not run: <why>", which the product's code cannot claim.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t#]*$")
NOT_RUN = re.compile(r"^\W*not run\b[\s*_`]*:[\s*_`]*(.*)", re.I)
PLACEHOLDER = re.compile(r"(to be|tbd|todo|yet|pending|later|\W*$)", re.I)
READ = re.compile(r"\b(?:reviewed|folded) at\W+([0-9a-f]{7,40})\b", re.I)
AFTER = re.compile(r"\bmerge after #(\d+)", re.I)
PRODUCT = ("api/", "web/")


def git(*args: str) -> subprocess.CompletedProcess[str]:
    """Run git where the check runs."""
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")


def review(body: str) -> str | None:
    """What stands under the heading "Review", its own subheadings included."""
    level, found = 0, []
    for line in body.splitlines():
        heading = HEADING.match(line)
        if level and heading and len(heading[1]) <= level:
            break
        if level:
            found.append(line)
        elif heading and re.fullmatch(r"review( pass)?", heading[2], re.I):
            level = len(heading[1])
    return "\n".join(found).strip() if level else None


def problem(body: str, base: str, head: str) -> str | None:
    """Why the text does not say what was reviewed, or None.

    What a merge of the base brought in was reviewed there, so only the branch's own files count.
    """
    section = review(body)
    if not section:
        return "its text has nothing under a heading 'Review'"
    own = git("diff", "--name-only", f"{base}...{head}").stdout.splitlines()
    own = [name for name in own if not name.endswith(".md")]
    commits = READ.findall(section)
    if not commits:
        why = NOT_RUN.match(section)
        if not why or PLACEHOLDER.match(why[1]):
            return "its review says neither 'Reviewed at `<commit>`' nor 'Not run: <why>'"
        product = [name for name in own if name.startswith(PRODUCT)]
        return f"it changes the product, which needs a review: {product[0]}" if product else None
    if git("merge-base", "--is-ancestor", commits[-1], head).returncode:
        return f"{commits[-1]}, which its review names, is no commit of this branch"
    since = git("diff", "--name-only", commits[-1], head).stdout.splitlines()
    unseen = [name for name in since if name in own]
    if unseen:
        return f"changed after {commits[-1]}, so not reviewed: {', '.join(unseen[:5])}"
    return None


def is_open(number: str) -> bool:
    """Whether a pull request of this repository is still open."""
    path = f"repos/{os.environ['GITHUB_REPOSITORY']}/pulls/{number}"
    done = subprocess.run(
        ["gh", "api", path, "--jq", ".state"], capture_output=True, text=True, check=True
    )
    return done.stdout.strip() == "open"


def refusal(pr: dict) -> str | None:
    """Why a ready pull request may not be merged, or None."""
    body = pr["body"] or ""
    if pr["base"]["ref"] != "main":
        return f"it goes into {pr['base']['ref']} and not into main, so it stays a draft"
    waits = [number for number in AFTER.findall(body) if is_open(number)]
    if waits:
        return f"it waits on #{waits[0]}, which is open"
    return problem(body, "origin/main", pr["head"]["sha"])


if __name__ == "__main__":
    pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8")).get("pull_request")
    if not pr or pr["draft"]:
        print("pull request: a draft, or none, so nothing to say yet")
        sys.exit(0)
    why = refusal(pr)
    print(f"pull request: {why or 'ready, and its text says what was reviewed'}")
    sys.exit(bool(why))
