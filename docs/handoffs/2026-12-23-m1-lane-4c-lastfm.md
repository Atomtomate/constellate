# M1: Last.fm's scrobbles, the plays between two Spotify exports
**Summary:** `python -m constellate.poll lastfm-scrobbles` stores the owner's scrobbles since the last poll, until a Spotify export replaces them. It has not read the real service yet: that needs the owner's Pro account and key.
**State:** Open — the PR waits for the two it is stacked on, and issue #12 for what is listed at the end.

## What was done

Last.fm changed its API terms, so the record comes first: `docs/08` quotes what the owner was asked on 2026-12-23 and their answer, `docs/01` §6 has the terms as they read today, and `docs/02` §4 what they mean for the log.

The adapter reads every scrobble from a day before the newest one stored, 30 days back on its first run. To run it, set `CONSTELLATE_LASTFM_USER` and `CONSTELLATE_LASTFM_API_KEY` in `api/.env`.

Two things keep to the terms. A poll is refused at 40 MB held. `python -m constellate.forget lastfm-scrobbles` deletes everything Last.fm brought, for the day the account or the agreement ends; it wants the key out of the settings first. What an export does with scrobbles is `docs/02` §4's rule for every live play and not this PR's.

## How it was verified

On invented answers in both of the shapes Last.fm is known to send, on SQLite locally and on Postgres in CI. Each rule was broken once on purpose, 40 breaks: a test failed for 39, and the lock's own test needs Postgres.

## What remains open

- **Before the first real run:** the owner's decision on #45, and Last.fm's credit and link in the web client, which its terms require (#12's comment).
- **After it:** #12's three questions, answered on the owner's own scrobbles, and the live answer's shape, which so far comes from public recordings of the service.
- **Two limits.** Last.fm does not say which app a scrobble came from, so the account should be connected to Spotify only. A play that reaches Last.fm more than a day after a newer one is missed until the next export.
