# The collection comes first, and nothing records
**Summary:** the owner turned the project around; scope, roadmap, open questions and ADR-0003 now say so, and every lane that built on recording has stopped.
**State:** Open — the owner is being asked what the collection's first step is.

## What was done

The owner decided two things on 2026-12-23: Constellate gathers what they choose themselves, with
their own reviews and details; and the history files of Spotify and YouTube stay, only to choose
from. `docs/00`, `02`, `07`, `08`, `README.md` and ADR-0003 were changed to that. Nothing in the
code changed.

What these documents derive from the two decisions is the coordinator's reading: that Last.fm, the
poller, the daily capture and the split of the totals are dropped, and that M2 is next.

## How it was verified

`scripts/check_docs.py`, and one review pass (`docs/reviews/main-qw1egv/pr-review.md`).

## What remains open

- What the owner wants to add first, write down about an entry, and how they add it. The plan for M2
  follows the answers; none is written before.
- PR #60 goes on, because an import must be right before the owner's file arrives, around
  2027-01-22. #59, #62 and #64 are closed when this has merged, and issues #11 to #14 and #29 with
  them.
- Code on `main` that only a live source would use, and the root `CLAUDE.md` with the overlay, which
  still describe a log: the text for the two is in this pull request's body, for the owner's yes.
- Where it runs (Q-E).

## What carried it

Asking one question about the goal in plain words. It was the first the owner was asked that did not
assume the goal.
