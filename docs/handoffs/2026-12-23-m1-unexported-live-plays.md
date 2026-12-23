# M1: a live play the export covers and does not hold is deleted
**Summary:** Once a whole Spotify export is in, the live plays of its time that it does not hold are deleted, so that none counts twice.
**State:** Open — the PR is stacked on the export hardening and waits for that to merge. The Last.fm adapter comes next, on top of this.

## What was done

The Spotify importer deletes them at its end, through `services/retention.py`, for the poller and Last.fm alike. `docs/02` §4 has the rule and why, ADR-0003 the third reason to delete an observation.

## How it was verified

On SQLite here and on Postgres in CI. In the backend coordinator's simulation of the sampler, 20 invented days with four seeds, 9 to 12 live plays were left over before and none after, and every exported play was in the log once with its time. Each part was broken once on purpose, 17 breaks: a test failed for 14, two change nothing today, and the lock's own test needs Postgres.

## What remains open

- **The owner was not asked.** The coordinator decided the rule, and a deleted live play cannot be brought back.
- A row that is rejected for good keeps every live play in the log, because nothing is deleted while a record is missing. The import prints `partial; rejected N` for such a file.
- A folder that lacks one of its audio files still counts as covering that file's time. Its plays come back from the export once the file is given.
- The import reads the audio files a second time, which took 14 s for an invented 160,000 plays.
