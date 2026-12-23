"""Print the reviewer's brief for a branch, so that a brief never re-scopes the reviewer.

    python scripts/review_briefs.py --pr 123 --what what.md [--known known.md] [--since SHA]

Run it in the branch's worktree, before the pass. What to look for is the definition's
(`.claude/agents/pr-review.md`); this says where, what the branch is, and what is known. The diff
is measured and not described: a caller once called 2,840 lines of Python "docs only". The order
of remedies is the owner's, of 2026-09-14. `--since` briefs a second pass over the fixes alone.
"""

import argparse
import subprocess
import sys
from collections import Counter
from pathlib import Path

BRIEF = """\
Review the branch `{branch}` (pull request #{pr}) of `Atomtomate/constellate`. Your definition says \
what you look for; this brief says only where, and what is already known.

Where: the worktree `{worktree}`, on that branch at `{head}`. Read `{diff}`. {scope}Edit no file \
but your report, and commit nothing.

What the branch is, as the caller describes it:

{what}

What the branch is, measured: {census}. Where the two disagree, the measurement counts.

What the caller reports (a claim about what was verified is the branch's own account, and you \
re-run one that a finding would turn on):

{known}

Where a finding needs a remedy, recommend the strongest one that can carry it, in this order: \
code that makes the mistake impossible, then a test that fails when the invariant breaks, then a \
check under `scripts/` with a countable answer, then prose, and prose only when none of the three \
can express it, saying which and why.

Write your report to `.work/{report}` in this worktree (create the directory; git ignores it), in \
the shape your definition's `## Report` gives, at most 80 lines, opening with `Reviewed at \
{head}`. Friction and what carried you are sections of that report: write no file for them. Return \
what that section asks for, in at most ten lines.
"""


def git(*args: str) -> str:
    """What git answers in this worktree; its own message when it cannot."""
    done = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        sys.exit(f"brief: git {args[0]}: {done.stderr.strip()}")
    return done.stdout.strip()


def census(numstat: str) -> str:
    """Files, lines in and lines out, by the kind of file they are in."""
    added, removed, files = Counter(), Counter(), 0
    for line in numstat.splitlines():
        plus, minus, name = line.split("\t")
        files += 1
        if plus != "-":
            kind = Path(name).suffix or "no extension"
            added[kind] += int(plus)
            removed[kind] += int(minus)
    largest = [kind for kind, _ in (added + removed).most_common(8)]
    kinds = ", ".join(f"{kind} +{added[kind]:,} / -{removed[kind]:,}" for kind in largest)
    return f"{files} file(s), +{added.total():,} / -{removed.total():,} lines ({kinds})"


def hold_to_the_newest_fleet() -> None:
    """Stop when the agents used here trail their repository; nothing else says so."""
    if not Path(".claude/agents/.git").exists():
        sys.exit("brief: .claude/agents is empty; `python infra/ready.py fleet` fills it")
    git("-C", ".claude/agents", "fetch", "--quiet", "origin", "main")
    behind = git("-C", ".claude/agents", "rev-list", "--count", "HEAD..origin/main")
    if behind != "0":
        sys.exit(f"brief: .claude/agents is {behind} commits behind. Move it first and commit: "
                 "git -C .claude/agents checkout -q origin/main")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pr", required=True, type=int)
    parser.add_argument("--what", required=True, type=Path, help="file: what the branch is")
    parser.add_argument("--known", type=Path, help="file: what is already known")
    parser.add_argument("--base", default="main", help="the branch the pull request goes into")
    parser.add_argument("--since", help="a second pass: the commit the first one read")
    args = parser.parse_args()
    hold_to_the_newest_fleet()
    git("fetch", "--quiet", "origin", args.base)
    span = f"{args.since or 'origin/' + args.base}...HEAD"
    print(BRIEF.format(
        branch=git("branch", "--show-current"),
        pr=args.pr,
        worktree=git("rev-parse", "--show-toplevel"),
        report="review-of-the-fixes.md" if args.since else "review.md",
        head=git("rev-parse", "--short=12", "HEAD"),
        diff=f"git diff {span}",
        scope="This is a second pass: these are the fixes made since the first, and whether one "
        "undid a finding is part of it. " if args.since else "",
        what=args.what.read_text("utf-8").strip(),
        census=census(git("diff", "--numstat", span)),
        known=args.known.read_text("utf-8").strip() if args.known else "Nothing. No size estimate and no "
        "test budget was given.",
    ))
