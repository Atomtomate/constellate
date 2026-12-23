# M1: the poll driver, the command every polled source runs through
**Summary:** `python -m constellate.poll [source ...]` runs the polled sources named, or all of them; one failure never stops the next, leaves a failed run and shows no secret. No source is registered yet.
**State:** Open — the PR waits for the coordinator's merge. The Last.fm adapter is this lane's next PR, and issue #14 stays open for the scheduled tasks.

## What was done

`poll.py` runs each source in `SOURCES` once through `ingest`. A source is added there by one line: its adapter's class and the names of the settings the constructor takes. While one of those is not set the source is skipped, and the log names the setting. How a failure is worded is `SourceAdapter.fetch`'s contract.

Sources can be named because they are due at different times: the sampler every few minutes, a daily pull once a day. So #14 writes one scheduled task per interval, each naming its sources.

This is the half of the Last.fm lane that every polled source needs. Last.fm stopped on its terms, which had changed. The owner has since chosen every path the coordinator offered, Last.fm with a paid Pro account among them ("All of these.", 2026-12-23).

## How it was verified

With fake sources, in the API suite on SQLite locally and on Postgres in CI. The driver was broken on purpose in sixteen ways, and a test failed for each. No real source has run through it.

## What remains open

- **The Last.fm adapter**, next, on `claude/m1-lane-4c`: `b5402f0` there (local, not pushed) holds the deletes and the size count its terms need, invented fixtures in both response shapes, and the adapter's design in its message.
