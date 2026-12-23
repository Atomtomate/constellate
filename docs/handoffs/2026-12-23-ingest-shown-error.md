# A failed import is worded as every other failure is
**Summary:** `ingest` passes what an adapter raises through `shown_error` before it stores or raises it, so an import, the poller and the lengths command say a failure in one way.
**State:** Open — the PR waits for the coordinator's merge.

## What was done

`services/ingest.py` words the failure itself, so the poller's wrapper only builds its source. "the file is not a JSON array" is now a plain `RuntimeError`, the kind whose text is kept. The importers print the same words they store, for a file that cannot be read too, and log the traceback, which names the failing line and not the error's text.

## How it was verified

The changed tests failed before the change and pass after it, with both suites, SQLite and Postgres 17.

## What remains open

- `services/enrich.py` writes its failed run in the same way as `ingest` did before the review: when that write fails too, the log does not name the first failure. Left as it is, since both failures would have to come together and nothing wrong is stored.
