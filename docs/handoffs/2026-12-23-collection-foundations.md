# Two foundations of the collection, as proposals
**Summary:** ADR-0005 gives the collection tables of its own, with what each kind asks for as rows; ADR-0006 lets its pages come from the API program. Both are Proposed.
**State:** Open — the owner answers one question for each; then the documents that the ADRs name follow.

## What was done

Two ADRs, answering Q-I and Q-J. No product code and no migration.

## How it was verified

- The form that changes with the kind was built twice on one backend, as pages and in React, and
  walked through in Chromium at 390 pixels: share, sign in, add, change, take a detail away, rename
  it, put it back, find it.
- Lost connection and ended sign-in while saving were tried on both.
- Storage was tried on SQLite, and details of a single entry on Postgres 17 as well.
- An agent argued both questions without being told the recommendation, though it saw the names of
  the two drafts in the folder. It chose the same on both, and differed on one point, which is in
  ADR-0005's alternatives.
- The trial is `trials/patches/kinds-both-ways.patch` on the branch `claude/review-trials`, with its
  known faults in `trials/README.md`. It is not a base to build on.
- Not tried: a real phone, a real share from Spotify or YouTube, installing the site.

## What remains open

- The first version needs, besides what the ADRs say: icons in the manifest, or Chrome does not
  install the site and the Share button does not offer it; a database made with a UTF-8 locale, because Postgres
  finds "Ägypten" for "ägypten" with `en_US.utf8` and not with `C` (tried on 17; the tests' SQLite
  never does); and a question before an entry is removed.
- `api/src/constellate/main.py` sets `root_path`, which FastAPI now calls deprecated. ADR-0006's own
  `/api` prefix would end that; without it, it needs a small change of its own.
- The trial dropped what was typed under one kind when another was chosen before saving. ADR-0005's
  fourth rule forbids that.
- Q-J in `docs/08-open-questions.md` says further clients went with the recording. Q-F still plans
  apps that add an entry; the line is corrected whatever the owner answers.
