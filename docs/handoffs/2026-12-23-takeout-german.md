# The Takeout importer reads a German account's history
**Summary:** `python -m constellate.importers.youtube_takeout <zip>` finds and imports a German JSON history as it does an English one, and refuses a file in any other language whole.
**State:** Open — its PR is ready and waits for the coordinator's merge; issue #16 stays open until the owner's real Takeout imports.

## What was done

`sources/youtube_takeout.py` holds one `Language` per account language and reads which one from the
file's `activityControls`. A third language is one more entry in `LANGUAGES`. A video titled by its
own URL is an event with no item. The PR body has the rest.

## How it was verified

The API suite on SQLite locally, and on Postgres in CI. The parser also read a public German sample
of three rows and a public English one of 38, from their raw bytes. No real export was read.

## What the owner's file must settle

- The German wording of app use, deleted posts, removed videos and any row with no URL. They are
  rejected until then, so the run is `partial`; the log names each cause and its first index.
- Whether a German unavailable video reads `<URL> angesehen`, which is inferred.
- Whether every row's language agrees. A file naming two known ones is refused.
