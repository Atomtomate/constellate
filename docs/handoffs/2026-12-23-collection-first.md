# The collection comes first, and nothing records
**Summary:** the owner turned the project around; scope, roadmap, open questions and ADR-0003 now say so, and every lane that built on recording has stopped.
**State:** Open — the owner is being asked what the collection's first step is.

## What was done

The owner decided four things on 2026-12-23, listed at the head of `docs/00-vision-and-scope.md`:
collect what they choose, record nothing, patterns later and second, artists and channels first by
the phone's Share button. The scope, the model, the architecture, the roadmap, the open questions,
both source documents, ADR-0002, ADR-0003 and the README follow. No code changed.

The rest is the coordinator's reading, and marked so where it stands: every live source is set
aside, M1 ends with the two imports, and M2 starts now.

## How it was verified

`scripts/check_docs.py`, and one review pass (`docs/reviews/main-qw1egv/pr-review.md`).

## What remains open

- What the owner wants to write down about an artist or a channel, and whether they keep favourites
  somewhere already. The plan for M2 follows; none is written before. Q-H goes with it.
- PR #60 goes on: an import must be right before Spotify's file arrives, around 2027-01-22. PRs #59,
  #62 and #64 stay drafts, untouched.
- Whether the log stays at all. A trial by the project's reviewer says that a list of titles to
  choose from needs no stored plays and half the code. The patterns the owner wants do need them, so
  nothing is removed; the owner is asked when the trial's page is ready.
- The root `CLAUDE.md` and the overlay still describe a log. The text for both is in this pull
  request's body, for the owner's yes.
- Where it runs, and on which store (Q-E).

## What carried it

Asking one question about the goal in plain words. It was the first the owner was asked that did not
assume the goal.
