# An export file that cannot be read leaves a failed run
**Summary:** A damaged or oversized export file now leaves a `failed` run naming it, for both importers, so the Sources screen shows it.
**State:** Open — PR #55 is ready and waits for the coordinator's merge.

## What was done

`importers/files.py` calls `unreadable` for a file whose read raises, and `record_unreadable` writes the run, without a hash, so a good copy is new. A zip that does not open is one such file, whatever it raises.

## How it was verified

407 tests on SQLite locally, and in CI on Postgres too. Each new rule was broken once and a test seen to fail. The screen itself was not opened.

## What remains open

A zip cut short by a broken download is not recognised as a zip: it is read as JSON, and its failed run names no file, as no failed run from `ingest` does.
