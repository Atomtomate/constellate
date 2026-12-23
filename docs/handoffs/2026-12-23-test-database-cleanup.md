# The Postgres test run removes its database while autovacuum is in it
**Summary:** The suite's cleanup ends its own stray connections and then drops the database plainly, since `WITH (FORCE)` fails when an autovacuum worker is there.
**State:** Open — the PR waits for the coordinator's merge.

## What was done and verified

`api/tests/conftest.py` only. It failed once in 14 Postgres runs of the cloud session of this day, after every test had passed, and in none of CI's. In a throwaway Postgres 17 with a worker held in the database and a stray connection open, the old statement failed three times of three and the new ones passed three times of three.

## What remains open

Nothing.
