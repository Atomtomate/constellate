# The collection comes first, and nothing records
**Summary:** the owner turned the project around; scope, roadmap, open questions and ADR-0003 now say so, and every lane that built on recording has stopped.
**State:** Open — the owner is being asked what the collection's first step is.

## What was done

The owner decided four things on 2026-12-23, listed at the head of `docs/00-vision-and-scope.md`:
collect what they choose, record nothing, patterns later and second, artists and channels first by
the phone's Share button. The scope, the model, the architecture, the roadmap, the open questions,
both source documents, ADR-0002, ADR-0003 and the README follow. No code changed.

The rest is the coordinator's reading, and marked so where it stands: every live source is set
aside, and M2 starts now. M1 ended later that day, by the owner's decision, without the import of
the real files: the roadmap says why.

## How it was verified

`scripts/check_docs.py`, and one review pass ([report](https://github.com/Atomtomate/constellate/blob/7a80340/docs/reviews/main-qw1egv/pr-review.md)).

## What remains open

- What the owner wants to write down about an artist or a channel, and whether they keep favourites
  somewhere already. The plan for M2 follows; none is written before. Q-H goes with it.
- PRs #59, #62 and #64 stay drafts, untouched.
- Whether the log goes for good. The first version of this note said that the patterns need it;
  two trials read them from the files directly, so that was wrong. The owner is asked once the
  collection is in use.
- ADR-0003 needs a dated revision for #60: an offline play starts at the device's stamp, and a
  record whose identifier changed is known by its start and length.
- Q-I and Q-J, before the first table and the first form.
- The root `CLAUDE.md` and the overlay still describe a log. The text for both is in #68's body
  and in #57's and #60's, for the owner's yes.
- Where it runs, and on which store (Q-E).

## What carried it

Asking one question about the goal in plain words. It was the first the owner was asked that did not
assume the goal.
