# Two foundations of the collection: one proposed, one answered
**Summary:** ADR-0005 gives the collection tables of its own, with what each kind asks for as rows. A second proposal, pages from the API program, was turned down.
**State:** Open — the owner decided on tables apart from the record; how the data inside is structured is reworked in ADR-0005 and asked again.

## What was done

ADR-0005 for Q-I. For Q-J the owner kept two programs, against the recommendation: ADR-0002 has the
note and what was tried. No product code and no migration.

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
- `api/src/constellate/main.py` sets `root_path`, which FastAPI now calls deprecated. It needs a small
  change of its own, against `docs/03-architecture.md`, "One origin".
- The trial dropped what was typed under one kind when another was chosen before saving. ADR-0005's
  fourth rule forbids that.
