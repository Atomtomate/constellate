# The Takeout importer reads a German account's history
**Summary:** `python -m constellate.importers.youtube_takeout <zip>` finds and imports a German JSON history as it does an English one, and refuses a file in any other language whole.
**State:** Open — its PR is ready and waits for the coordinator's merge; issue #16 stays open until the owner's real Takeout imports.

## What was done

`sources/youtube_takeout.py` holds one `Language` per account language, its file name included; a
third is one more entry in `LANGUAGES`. A draft may now name an item without describing it
(`docs/02` §2), so a new watch of a removed video keeps the item the log has. The PR body has the
rest.

## How it was verified

The API suite on SQLite, and on Postgres in CI. The parser also read public samples, one German (3
rows) and one English (38). No real export was read.

## What the owner's file must settle

- The German wording of app use, deleted posts, removed videos and any row with no URL. Until then
  those rows are rejected and the run is `partial`; the log names each cause and its first index.
- Whether a German unavailable video reads `<URL> angesehen`, which is inferred.
