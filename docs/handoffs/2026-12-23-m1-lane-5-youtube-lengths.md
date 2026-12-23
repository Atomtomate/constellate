# M1 Lane 5, the YouTube half: how long each video is
**Summary:** `python -m constellate.enrich` fetches the length of every YouTube video the log names into the cache, refreshes rows over 25 days and deletes those over 30. The timeline and totals already read it.
**State:** Open — the PR waits for the coordinator's merge and first real call; the lane closes only once Lane 8 schedules the command.

## What was done

A `CatalogueAdapter` answers for a list of ref values, one mapping per request, with the `Catalogue`
facts the drafts already carry, or None for a value it does not know. `youtube-data-api` is the first.
`services/enrich.py` stores each answer as it comes, so a failed run keeps its part and the next asks
only for the rest. Deleting is a step of its own that runs first, without a key too: the 30 days bind
whatever is stored.

## How it was verified

By the API suite, on SQLite locally and on Postgres in CI, with YouTube answered in process, and by
breaking the code in 26 ways, each of which a test caught. **Not verified:** a real answer from
YouTube. The coordinator makes that call after the merge.

## What remains open

- **What YouTube answers for a removed video.** The code takes it to be left out; `docs/01` §4 also
  allows a `videoNotFound` error and says it is not verified which. As an error it would fail the
  run at that call every day, and no later video would be asked about. The first real call should
  therefore hold a removed video's id beside a live one, and `docs/01` §4 records the answer. If it
  is the error, `lookup` has to ask that call's ids one by one.
- **`docs/07-roadmap.md`** still says lengths are not fetched; the record step corrects it.
- **The schedule** (Lane 8, #14). The command deletes only when it runs, so with one run a day a row
  YouTube never refreshed can stay up to a day past the 30. No read shows it.
- **A stream watched while live** has no length until its row is asked again, after 25 days.
- **Spotify's `GET /tracks` and the ISRC merge**, the lane's other half, trail Lane 4d.
