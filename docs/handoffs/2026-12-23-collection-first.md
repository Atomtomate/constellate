# The collection comes first, and nothing records
**Summary:** the owner turned the project around; scope, roadmap, open questions and ADR-0003 now say so, and every lane that built on recording has stopped.
**State:** Open — M2's plan waits for Q-H, Q-I and the form.

## What was done

The owner first decided four things on 2026-12-23, listed at the head of
`docs/00-vision-and-scope.md`: collect what they choose, record nothing, patterns later and second,
artists and channels first by the phone's Share button. A fifth, on the form, was added the same
day. The scope, the model, the architecture, the roadmap, the open questions, both source documents,
ADR-0002, ADR-0003 and the README follow. No code changed.

The rest is the coordinator's reading, and marked so where it stands: every live source is set
aside, and M2 starts now. M1 ended later that day, by the owner's decision, without the import of
the real files: the roadmap says why.

## How it was verified

`scripts/check_docs.py`, and one review pass ([report](https://github.com/Atomtomate/constellate/blob/7a80340/docs/reviews/main-qw1egv/pr-review.md)).

## What remains open

- The form. The owner turned down two sketches, an app and an encyclopedia, and works it out in an
  interface session of its own. What an entry holds and how it is shown is settled there. The
  storage proposal in #74 is checked against the result.
- The plan for M2, once Q-H and Q-I are answered and the form is settled. Q-J is answered: the
  website stays a project of its own. The collection is stored apart from the log; Q-I now asks how
  its data is structured. What an entry holds and what comes first are decided and stand in the
  roadmap. Where the owner's other existing favourites come from is asked with it.
- PRs #59, #62 and #64 are closed without merging, by the owner's decision of 2026-12-23. Their
  branches stay: `claude/m1-lane-4d`, `claude/m1-unexported-live`, `claude/m1-lane-4c`.
- Whether the log goes for good. The first version of this note said that the patterns need it;
  two trials read them from the files directly, so that was wrong. The owner is asked once the
  collection is in use.
- ADR-0003 needs a dated revision for #60: an offline play starts at the device's stamp, and a
  record whose identifier changed is known by its start and length.
- Where it runs (Q-E). The store stays Postgres.
- Since 2026-12-23 a technical fact in an instruction file may follow the code without a question.
  What changes a rule, the project's aim or what a session may do still goes to the owner first.

## What carried it

Asking one question about the goal in plain words. It was the first the owner was asked that did not
assume the goal.
