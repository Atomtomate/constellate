"""Who reviews a PR here, where the report goes, the cap it keeps, and where a branch's pass
stands against its commits.

Shared by `check_prs.py`, which will not call a PR ready until the reviewer's report is
among its changed files and none of its commits has outrun it; `review_briefs.py`, which
tells the reviewer where to write it; `check_docs.py`, which holds it to the cap;
`hook_stop.py`, which refuses a turn end that leaves a pass owed or stale; and
`failure_ledger.py`, which reads the reports back. Each of those carried its own copy of one
of these facts once -- the roster in two scripts (#193), the "Review pass" parse in one --
and a fact stated twice is where the brief and the gate drift apart.

Not a script -- it answers nothing and exits nowhere.
"""

from __future__ import annotations

import re
from pathlib import Path

import git_cmd

#: The one agent the pre-review pass runs (root `CLAUDE.md`); its definition, in
#: `.claude/agents/`, owns the report's shape.
REVIEWER = "pr-review"
#: What a first report is renamed to before a second pass writes its own.
FIRST_REPORT = f"{REVIEWER}-first-pass.md"
#: The line a report opens with, naming the commit the reviewer read.
REVIEWED_AT = re.compile(r"^Reviewed at `?([0-9a-f]{7,40})`?\.?\s*$")
#: The definition's cap on a report, in lines.
REPORT_CAP = 80
#: What clears a stale pass, as `hook_stop.py` and `check_prs.py` both tell it. The second way
#: is for a lint fix or a merge, which earn no pass: the edited report is what moves the
#: baseline `pass_state` reads.
STALE_REMEDY = (
    "where they added logic, run a second pass over them (`review_briefs.py --since`); where "
    "they did not, name them in the report with why they earn no pass, and commit it"
)

#: CommonMark: the hashes are followed by at least one space, so `#119 was merged early` is
#: an issue reference in prose, not a level-1 heading that would end the section early.
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
REVIEW_PASS = re.compile(r"review pass", re.IGNORECASE)


def label(word: str) -> re.Pattern[str]:
    """The pattern for a `Label: reason` line a PR body states, however it is emphasised.

    A body is written to be read, so the same statement arrives as `Not run: ...`,
    `**Not run:** ...` and `**Not run** — ...`, and the reason is what follows either way.
    Hand-written, the grammar drifted the moment it was written twice: `reviews.NOT_RUN`
    tolerated emphasis before the word and not after it, so `**Not run:** a record PR` was
    read as a reason of `** a record PR` and `**Not run** - a record PR` as no statement at
    all (PR #293's parsimony and tech reviews, from different directions). One factory, so a
    second label cannot invent a third grammar.
    """
    return re.compile(rf"^[\s_*—–-]*{re.escape(word)}[\s_*`]*[:—–-][\s_*`]*(\S.*)", re.IGNORECASE)


#: The exception's statement -- "Not run: a docs-only record PR" -- a reason after the colon,
#: captured so a run can print the reason it is standing down on rather than only obeying it.
NOT_RUN = label("not run")

#: A path that is prose: a commit touching only these after the reports is the closing step's
#: record-keeping, not work the pass never saw. Anything else -- code, a generated contract,
#: a hook's settings, a generator under `docs/` -- is.
PROSE_SUFFIX = ".md"


def report_dir(branch: str) -> str:
    """Where `branch`'s reports go: `docs/reviews/<branch>`, a leading `claude/` dropped.

    `.claude/agents.local.md` states the rule and this states it in code, so the brief that
    sends a reviewer somewhere and the gate that looks for it there cannot disagree. One
    spelling, not two: the tolerance `check_prs.py` once had for `docs/reviews/claude/<slug>/`
    excused a spelling the record has never used (#193 review).
    """
    return f"docs/reviews/{branch.removeprefix('claude/')}"


def reviewed_at(text: str) -> str | None:
    """The sha a report says it read, from its first lines; None for a report without one."""
    for line in text.splitlines()[:5]:
        match = REVIEWED_AT.match(line.strip())
        if match:
            return match.group(1)
    return None


def review_pass_section(body: str) -> str | None:
    """The text under the first "Review pass" heading of a PR body, or None when there is none.

    Ends at the next heading of the same or a higher level, so a subsection inside the
    review pass ("Dismissed", say) still counts as its content. Whatever the heading itself
    carries after "Review pass" is prepended, so a placeholder written into the heading is
    seen. An empty string means the heading is there and nothing is under it.
    """
    lines = body.splitlines()
    for index, line in enumerate(lines):
        match = HEADING.match(line)
        if not match or not REVIEW_PASS.search(match.group(2)):
            continue
        level = len(match.group(1))
        tail = REVIEW_PASS.split(match.group(2), maxsplit=1)[1].strip()
        section: list[str] = [tail] if tail else []
        for later in lines[index + 1 :]:
            inner = HEADING.match(later)
            if inner and len(inner.group(1)) <= level:
                break
            section.append(later)
        return "\n".join(section).strip()
    return None


def not_run_reason(pr: dict) -> str | None:
    """The reason a PR gives for not running the pass, or None when it claims none.

    The rule's own exemption, in the root ``CLAUDE.md``: a record-only PR -- docs, tooling,
    bookkeeping, no behaviour or decision content -- may be marked ready with a Review pass
    section that says the pass was not run and why. That statement stands in for the
    report, for the gate and for the hook alike.
    """
    section = review_pass_section(pr.get("body") or "")
    if not section:
        return None
    match = NOT_RUN.match(section)
    return match.group(1).strip() if match else None


def _touches_more_than_prose(root: Path, commit: str) -> bool:
    """Whether `commit` changes any file that is not Markdown; a merge is read against its
    first parent, so what it brought in from `main` counts as its change."""
    paths = git_cmd.lines(
        root, "diff-tree", "--no-commit-id", "--name-only", "-r", "-m", "--first-parent", commit
    )
    return any(not path.endswith(PROSE_SUFFIX) for path in paths if path)


def is_reviewer_report(name: str) -> bool:
    """Whether a file under `docs/reviews/` is the reviewer's report.

    The directory also holds the implementation agents' plans -- `impl-director.md` and the
    specialists' -- which carry no verdict and name no commit, so neither the cap nor the
    `Reviewed at` line is theirs. Nor is the reviewer's report on a plan, `pr-review-plan.md`,
    which read no code: the match is on the exact names.
    """
    return Path(name).name in (f"{REVIEWER}.md", FIRST_REPORT)


def report_path(branch: str) -> str:
    """The report of `branch`'s pass, by exact name: a `-first-pass` copy, or any other file
    in the directory, is not a pass (tech review of PR #238)."""
    return f"{report_dir(branch)}/{REVIEWER}.md"


def has_report(pr: dict) -> bool:
    """Whether the reviewer's report is among the PR's changed files.

    The pass read off the PR itself, which is all a script has when the branch is somebody
    else's worktree. `check_prs.py` asks it of a PR that claims to be ready and
    `close_report.py`, through `pass_folded`, of one that does not.
    """
    changed = {entry.get("path") for entry in pr.get("files") or []}
    return report_path(pr.get("headRefName") or "") in changed


def pass_folded(pr: dict) -> bool:
    """Whether this PR's diff carries the pass's report, or its body the exemption."""
    return bool(not_run_reason(pr)) or has_report(pr)


def _porcelain_path(line: str) -> str:
    """The basename `git status --porcelain` names on one line, renames taken at their target.

    A porcelain line is two status characters, a space, then the path; a rename or copy is
    `R  old -> new`, and the new name is the one on disk.
    """
    path = line[3:].strip().strip('"')
    if " -> " in path:
        path = path.split(" -> ")[-1]
    return path.rstrip("/").split("/")[-1]


def reports_in_flight(root: Path, branch: str) -> bool:
    """Whether a report of `branch`'s pass sits in the tree uncommitted: the pass is running or
    being folded, and a hook that would otherwise call it owed or stale stands aside.

    Only a reviewer's report counts. The directory also collects the implementation agents'
    plans, and an uncommitted plan used to read as a pass in flight -- which stood the hook
    down for exactly the session that had done the work and run no pass (tech review of
    PR #285, finding 2).

    `--untracked-files=all` is load-bearing: without it git collapses a wholly untracked
    directory to one `?? docs/reviews/<branch>/` line, whose basename is empty, and the first
    pass on a branch -- the case where the report is new -- reads as no pass at all (PR #285,
    where the first fix of this function had introduced it). `hook_stop.py` already passed the
    flag when asking the neighbouring question.
    """
    changed = git_cmd.lines(
        root, "status", "--porcelain", "--untracked-files=all", "--", report_dir(branch)
    )
    return any(is_reviewer_report(_porcelain_path(line)) for line in changed if line.strip())


def pass_state(root: Path, branch: str, head: str, base_ref: str | None) -> tuple[str, list[str]]:
    """Where `branch`'s review pass stands against its commits, and the commits at issue.

    The report (`report_path`) is committed with the fold or after it
    (`.claude/agents.local.md`, "Review reports"), so the newest commit touching it is
    where the pass stands and the fold rides with it; a later commit that changes more than
    Markdown is work the pass never saw -- a merge from `main` included, since resolving a
    conflict is authorship (PR #225, 2026-09-17). The walk is first-parent: what a merge brought
    in was reviewed on its own PR, and is the merge's one change here. Three answers:

    - ``("stale", commits)`` -- a report exists and these commits came after it;
    - ``("none", commits)`` -- no report, and these commits change more than Markdown;
    - ``("ok", [])`` -- nothing owed: only Markdown after the report, or no report and no code.

    `base_ref` bounds the branch's own commits (`trunk.ref`); without one the range is the
    whole history, which only a test repository has no trunk for. Each commit is one
    `sha  subject` line.
    """
    span = f"{base_ref}..{head}" if base_ref else head
    reports = git_cmd.lines(root, "log", "-1", "--format=%H", span, "--", report_path(branch))
    since = f"{reports[0]}..{head}" if reports else span
    candidates = git_cmd.lines(root, "log", "--first-parent", "--format=%h%x09%H%x09%s", since)
    commits = [
        f"{short}  {subject}"
        for short, full, subject in (line.split("\t", 2) for line in candidates if line)
        if _touches_more_than_prose(root, full)
    ]
    if commits:
        return ("stale" if reports else "none", commits)
    return ("ok", [])
