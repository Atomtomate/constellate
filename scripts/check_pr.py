"""May a pull request that is marked ready be merged, going by its text? The build runs this.

A draft passes. A ready one goes into `main`, waits on no open pull request ("merge after #N"), and
has a heading "Review". That section opens "Reviewed at `<commit>`", with "Folded at `<commit>`"
further down where findings were fixed: code that changed after the last of them was seen by nobody.
Or it opens "Not run: <why>", which neither the product nor the checks can claim.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t#]*$")
FENCE = re.compile(r"^(```+|~~~+).*?^\1", re.M | re.S)
NOT_RUN = re.compile(r"^\W*not run\b[\s*_`]*:[\s*_`]*(.*)", re.I)
PLACEHOLDER = re.compile(r"((to be (done|filled|run)|tbd|todo|not|will|pending|later)\b|<|\W*$)", re.I)
READ = re.compile(r"^\W*reviewed at\W+([0-9a-f]{7,40})\b", re.I)
#: Only where a sentence starts, since "not yet folded at" says the opposite.
FOLDED = re.compile(r"(?:^|[.;]\s)[\s*_`>-]*folded at\W+([0-9a-f]{7,40})\b", re.I | re.M)
AFTER = re.compile(r"\bmerge after((?:(?:[\s*_`,&]|and\b|PR\b)*(?:[\w.-]+/[\w.-]+)?#\d+)+)", re.I)
NUMBER = re.compile(r"([\w.-]+/[\w.-]+)?#(\d+)")
#: The product, and what every other change is checked by.
ALWAYS_READ = ("api/", "web/", "infra/", "scripts/", ".github/", ".githooks/", ".claude/settings.json")


def git(*args: str) -> subprocess.CompletedProcess[str]:
    """Run git where the check runs."""
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")


def review(body: str) -> str | None:
    """What stands under the heading "Review", its own subheadings included."""
    level, found = 0, []
    for line in FENCE.sub("", body.replace("\r\n", "\n")).splitlines():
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
    read = READ.match(section)
    last = [read[1], *FOLDED.findall(section)][-1] if read else None
    named = git("diff", "--name-only", "--no-renames", f"{base}...{head}").stdout
    if last:
        # A file set back to main's since it was read differs from main no more, but did change.
        named += git("log", "--no-merges", "--name-only", "--no-renames", "--format=",
                     head, f"^{last}", f"^{base}").stdout
    own = [name for name in named.splitlines() if not name.endswith(".md")]
    if not last:
        why = NOT_RUN.match(section)
        if not why or PLACEHOLDER.match(why[1]):
            return "its review opens neither 'Reviewed at `<commit>`' nor 'Not run: <why>'"
        needs = [name for name in own if name.startswith(ALWAYS_READ)]
        return f"it changes what always needs a review: {needs[0]}" if needs else None
    if git("merge-base", "--is-ancestor", last, head).returncode:
        return f"{last}, which its review names, is no commit of this branch"
    since = git("diff", "--name-only", "--no-renames", last, head).stdout.splitlines()
    unseen = [name for name in since if name in own]
    if unseen:
        return f"changed after {last}, so not reviewed: {', '.join(unseen[:5])}"
    return None


def state(number: str) -> str:
    """Whether a pull request of this repository is open or closed, or that there is none."""
    path = f"repos/{os.environ['GITHUB_REPOSITORY']}/pulls/{number}"
    done = subprocess.run(
        ["gh", "api", path, "--jq", ".state"], capture_output=True, text=True, encoding="utf-8"
    )
    return "not to be read as a pull request" if done.returncode else done.stdout.strip()


def refusal(pr: dict) -> str | None:
    """Why a ready pull request may not be merged, or None."""
    body = pr["body"] or ""
    if pr["base"]["ref"] != "main":
        return f"it goes into {pr['base']['ref']} and not into main, so it stays a draft"
    for elsewhere, number in NUMBER.findall(" ".join(AFTER.findall(body))):
        if elsewhere:
            return f"it waits on {elsewhere}#{number}; delete that line once it has merged"
        if (now := state(number)) != "closed":
            return f"it waits on #{number}, which is {now}"
    return problem(body, "origin/main", pr["head"]["sha"])


if __name__ == "__main__":
    pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8")).get("pull_request")
    if not pr or pr["draft"]:
        print("pull request: a draft, or none, so nothing to say yet")
        sys.exit(0)
    why = refusal(pr)
    print(f"pull request: {why or 'ready, and its text says what was reviewed'}")
    sys.exit(bool(why))
