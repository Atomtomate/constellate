# M1 Lane 4d: the Spotify playback sampler
**Summary:** `python -m constellate.poll spotify-poller`, fired every five minutes, puts each Spotify play in the log once it ends, with the time actually listened, podcasts included. `python -m constellate.spotify_sign_in` signs the owner in.
**State:** Open — the PR waits for the coordinator's merge, and the sampler for the owner's Spotify app and sign-in.

## What was done

A run samples `GET /me/player` for four and a half minutes and exits. The play that is open is the
source's cursor, stored after each sample. How a play opens, grows and closes is `docs/02` §2's, and
the plan, `docs/reviews/m1-lane-4d/impl-backend.md`, works five cases through in numbers. The tokens
live in a file beside `.env`. The poller now takes a lock per source, so a run that finds another at
it leaves at once and writes no run row.

## How it was verified

By the API suite, on a simulated Spotify and clock: 26 listening patterns, held against what was
played. 73 one-line breaks of the code each fail a test. On 1,500 random histories that change
something every few minutes, 0.5 % of the time is counted too much and 3.8 % is missed. The lock is
tested on Postgres, in CI. **Not verified:** a real answer from Spotify, and a real sign-in.

## What remains open

- **The scheduled task** (#14) has to fire the sampler every five minutes, in `api/`, where `.env`
  and the token file are. Over six minutes between two samples counts as the PC having slept.
- **The disconnect**, which Spotify's terms require, is this lane's next PR. It has to clear the
  source's cursor, which holds a whole answer, and the token file too; `docs/02` §4 names neither.
- **`docs/07-roadmap.md`** still says the poller is not built (#13): the record step corrects it.
- **The end of the sign-in is not announced beforehand**, which #13 asks for: the command prints the
  date, and a run fails and names the command once it has passed.
- **Whether `timestamp` behaves as documented**: compare `raw.timestamp` with `started_at` on the
  owner's first plays. It decides when an item was resumed, and what counts of a jump in a pause;
  if it is no help, a song resumed after silence can count up to three minutes too much.
- **A play split by sleep** while the music went on elsewhere counts its first part twice once the
  export arrives; the import shows it as `unmatched_live`.
