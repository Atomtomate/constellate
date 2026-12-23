# M1 Lane 4d, the Spotify playback sampler: plan

`python -m constellate.poll spotify-poller`, fired every 5 minutes, samples `GET /me/player` for
4.5 minutes and exits: 30 s after a sample that found something playing, 3 min after one that did
not, counted from the last run's sample too. Times below are seconds; song A is 213 long.

## How a play opens, grows and closes

- **Opens** at the first sample that finds an item playing. It began `position` ago if that fits
  since the last sample, with 5 s allowed for a slow answer. If not, it was resumed in its middle:
  it began at the answer's `timestamp` where that lies between the two samples, else now. After a
  sample at which nothing played, a later `timestamp` wins over the position. It is not believed in
  the last 5 s, where it may be the time of the answer. With no last sample, now.
- **Grows** by how far the position moved, never by more than the clock did. A position that went
  back while playing grows it by the clock. A paused play stays open and grows by nothing;
  if its position moved further than there was time to play, that was a jump and adds nothing, else
  it was played: a jump that fits the time counts too, since nothing tells the two apart.
- **Closes** when another item plays (it ended when that one began), when nothing does (it ended at
  this sample), or when the same item began again: the position went back, to no more than the time
  passed, and the play was within that time of its end, give or take 12 s, the longest crossfade.
  Its last stretch is capped by the clock and by what was left of the item.
- **Over 6 minutes between two samples** the PC slept: the play closes at the last sample, as it
  stood, and what plays now opens with nothing heard. One missed run stays inside the 6 minutes.

## The five cases

| Case | Samples (clock: position) | Heard | True |
|------|---------------------------|-------|------|
| Pause 50 to 150 | 40: 40, 70: 50 paused, 250: 150, 310: 210, 340: B at 27 | 40 +10 +100 +60 +3 = 213, ended 313 | 213 |
| Jump on, 50 to 150 | 40: 40, 70: 170 | 40 + min(130, 30) = 70 | 70 |
| Jump back, 80 to 20 | 70: 70, 100: 40 | 70 + 30 = 100 | 100 |
| A twice in a row | 190: 190, 220: 7 | 190 + min(30, 23) = 213, ended 213; then 7 | 213, 7 |
| Podcast resumed at 1800 | 0: nothing, 180: 1880, resumed at 100 | 80 by `timestamp`; without it 0, off by 80 < 180 | 80 |
| PC slept from 80 | 70: 70, 29000: B at 40 | 70, ended 70; B from 29000 | 80 |

## The cursor

`{"seen_at", "open": {"state", "started_at", "heard_ms", "position_ms", "playing"}, "not_before"}`,
instants in Unix ms. `state` is the answer the play opened with, from which the draft is built.
`not_before` is a 429's `Retry-After`, or an hour on if it names none; until then every run fails
without asking.

## Files

`sources/spotify_poller.py`; `spotify_tokens.py`, a leaf: the token file and the token endpoint;
`spotify_sign_in.py`, the command; `poll.py`; `config.py`; `run_lock` in `repos/sources.py`, taken
by `services/polling.py`;
`.gitignore`; their tests; `docs/02` §2; a line each in `docs/03` and `tests/conftest.py`.

## For the coordinator to know

1. `poll.py` changes by more than one line: the lock is taken for every source, before a run row
   exists, and the "no sources configured" branch goes, since there is one now.
2. A play split by sleep while the music went on elsewhere is one record in the export. It replaces
   the second part; the first stays, so that listening counts twice, and shows as `unmatched_live`.
3. The sign-in's end is printed at sign-in and told once it has passed, not announced before.
