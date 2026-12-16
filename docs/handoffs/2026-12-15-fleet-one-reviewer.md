# The fleet moves to one reviewer, `pr-review`
**Summary:** The submodule pointer moved to fleet `e1495f8`, and the scripts, the overlay, the root `CLAUDE.md` and `docs/CLAUDE.md` now name one reviewer and one report per branch.
**State:** Closed — PR #40, merged by the coordinator.

## What was done

The owner asked for the fleet update on 2026-12-15. A lane moved the pointer, rewrote
`scripts/reviews.py` and what reads it for one reviewer and an 80-line report, and answered
`pr-review` in the overlay. The coordinator applied the instruction-file text the lane had left
in the PR body, since a lane does not edit those files on a peer's word.

## How it was verified

The scripts suite, 362 tests, passes locally and in CI; `check_docs.py` is consistent. One
`pr-review` pass on `f9da1bf`: seven findings, dispositions in PR #40's body.

## What remains open

- A session started before this merge has no `pr-review` in its roster. Until it restarts, it
  runs a general-purpose agent that reads `.claude/agents/pr-review.md` first.
- Reports of the four old reviewers on `main` are no longer read as reports; the next `manager`
  runs `failure_ledger.py` from `b57d4db` for the period before this.
- `scripts/check_prs.py`'s docstring still says branch protection is not configured.
