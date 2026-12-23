# Sign-in and settings: limits, no-store, and a zone that is a place
**Summary:** A request body is at most 4 KiB, two passwords are checked at one time, signed-in answers are not cached, and `hash-password` and the time zone refuse what could not have been meant.
**State:** Open — PR #73 waits for the coordinator's merge.

## What was done

The PR body lists it; `docs/03-architecture.md`, "Bodies and caching", has the two rules a new route meets. The contract did not change.

## How it was verified

Both backends in the cloud session, each rule broken once on purpose, and a real uvicorn: a 16 MiB body is a 413 in the envelope, and `/health` answers in 2 ms while 48 sign-ins arrive. Every zone name was compared between Python and Postgres 17.

## What remains open

- A route that takes a longer body, as the collection's will, raises `MAX_BODY_BYTES` or gives the middleware a limit per route. FastAPI's `max_body_size` answers outside the error envelope; try it again when that changes.
