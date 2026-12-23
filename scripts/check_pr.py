"""May a pull request that is marked ready be merged, going by its text? The build runs this.

A draft passes. A ready one goes into `main`, waits on no open pull request ("merge after #N"), and
has a heading "Review". That section opens "Reviewed at `<commit>`", with "folded at `<commit>`"
further down where findings were fixed: code that changed after the last of them was seen by nobody.
Or it opens "Not run: <why>", which neither the product nor the checks can claim. Documents and the
fleet's pointer never count as code: a definition is reviewed in the fleet's own repository.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import git_cmd

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t#]*$")
FENCE = re.compile(r"^(```+|~~~+).*?^\1", re.M | re.S)
NOT_RUN = re.compile(r"^\W*not run\b[\s*_`]*:[\s*_`]*(.*)", re.I)
PLACEHOLDER = re.compile(
    r"((to be (done|filled|run)|tbd|todo|not|will|pending|later)\b|<|\W*$)", re.I
)
READ = re.compile(r"^\W*reviewed at\W+([0-9a-f]{7,40})\b", re.I)
FOLDED = re.compile(r"\bfolded at\W+([0-9a-f]{7,40})\b", re.I)
#: What stands before it in its sentence can say the opposite: "are not yet folded at".
SENTENCE = re.compile(r"[.;:]\s|\n(?=\W)")
AGAINST = re.compile(r"\b(not|will|once|until|yet|to be)\b|n't\b", re.I)
AFTER = re.compile(r"\bmerge after((?:(?:[\s*_`,&]|and\b|PR\b)*(?:[\w.-]+/[\w.-]+)?#\d+)+)", re.I)
NUMBER = re.compile(r"([\w.-]+/[\w.-]+)?#(\d+)")
#: The product, and what every other change is checked by.
ALWAYS_READ = (
    "api/", "web/", "infra/", "scripts/", ".github/", ".githooks/", ".claude/settings.json",
)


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


def last_read(section: str) -> str | None:
    """The last commit the section says was read or holds the fixes; None when none was read."""
    read = READ.match(section)
    last = read[1] if read else None
    for fold in FOLDED.finditer(section) if read else ():
        if not AGAINST.search(SENTENCE.split(section[: fold.start()])[-1]):
            last = fold[1]
    return last


def code(*args: str) -> list[str]:
    """The files git names, without the documents and the fleet's pointer."""
    names = git_cmd.out(*args, "--name-only", "--no-renames").splitlines()
    return [name for name in names if not name.endswith(".md") and name != ".claude/agents"]


def problem(body: str, base: str, head: str) -> str | None:
    """Why the text does not say what was reviewed, or None.

    What a merge of the base brought in was reviewed there, so only the branch's own files count.
    """
    section = review(body)
    if not section:
        return "its text has nothing under a heading 'Review'"
    last = last_read(section)
    own = code("diff", f"{base}...{head}")
    if not last:
        why = NOT_RUN.match(section)
        if not why:
            return "its review opens neither 'Reviewed at `<commit>`' nor 'Not run: <why>'"
        if PLACEHOLDER.match(why[1]):
            return f"its reason for no review reads like one still to come: '{why[1][:40]}'"
        needs = [name for name in own if name.startswith(ALWAYS_READ)]
        return f"it changes what always needs a review: {needs[0]}" if needs else None
    if git_cmd.run("merge-base", "--is-ancestor", last, head).returncode:
        return f"{last}, which its review names, is no commit of this branch"
    # A file set back to main's since it was read differs from main no more, but did change.
    own += code("log", "--no-merges", "--format=", head, f"^{last}", f"^{base}")
    unseen = [name for name in code("diff", last, head) if name in own]
    if unseen:
        return f"changed after {last}, the last commit its review names: {', '.join(unseen[:5])}"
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
