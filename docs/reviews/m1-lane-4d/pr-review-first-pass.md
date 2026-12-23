Reviewed at `8e4fbd8be873`.
**Verdict:** not ready — two ordinary listening patterns store a wrong time listened, and no test has either.
**Decisions:**
- One open play is the cursor; a pause keeps it open, over six minutes unseen closes it: recorded, `docs/02-domain-model.md` §2.
- A song starting again within 12 s of its end is a second play: recorded, the plan.
- The tokens and the sign-in date live in a file beside `.env`, no longer "source state beside the cursor": recorded, `docs/02-domain-model.md` §2.
- `poll.py` takes a lock per source, for every source: recorded, the plan and the PR body.
- An unanswered sample is missed, and only a run that ends that way fails: recorded, the PR body.
- A 429 that names no time is waited out for an hour: silent, only in `spotify_poller.py:45`.

**Measured:** package 492 lines and tests 533, against "about 500" each. SQLite in CI 10.67 s against 9.03 s on `main`, +1.64 s for a budget of 1.5 s; `main`'s last six runs span 7.8 to 12.0 s, so that is noise. Postgres 57.92 s; `main`'s last six span 30 to 64 s. The two new test files take 3.3 s here, 0.9 s of it the app's first import. No sleep, no network. Whole suite here: 531 passed, 3 skipped.

### 1. correctness · medium · `api/src/constellate/sources/spotify_poller.py:86` — a song paused, lost from sight and then resumed in its first three minutes is counted from its start again
Proof: `100 A, 150 A 50 paused, 400 -, 2000 A 50, 2163 -` through the tests' own `Player`, from second 0 or 60, gives A 50 s and then A 213 s from 1950; the truth is 50 and 163 from 2000. A PC that sleeps during the pause gives the same. The position "fits" the 3 min between idle samples, so `timestamp`, which has the resume, is never read. Up to 3 min too much, until the export corrects it.
Fix: keep the last seen URI and position in the cursor when a play closes or is found paused, and open the same item from there, `timestamp` deciding between a resume and a restart; add the script above as a case. Not tried here.

### 2. correctness · medium · `api/src/constellate/sources/spotify_poller.py:86` — a position one millisecond past the time between two samples turns 30 s of listening into none
Proof: `_opened` with samples 30,000 ms apart gives 30,000 heard at position 30,000 and 0 at 30,001; if the song before was skipped, `_step` credits those 30 s to it (A 90,000, B 0). Idle, it is 3 min. `now` is the PC's clock after each answer, so a slower previous answer, or one still naming the last song, is enough. How often is unknown without a real Spotify; `Player` answers in no time, so no test can show it.
Fix: allow a few seconds and clamp, `if position <= now - seen_at + LAG_MS: began = max(seen_at, now - position)`. With 5 s, all 67 existing sampling cases pass. Add a case whose answer lags.

### 3. correctness · low · `api/src/constellate/sources/spotify_poller.py:112` — moving the position of a paused podcast adds up to 3 min nobody heard
Proof: `100 E 0, 160 E 60 paused, 700 E 1500 paused, 2000 A` gives E 240 s; 60 were played. `docs/02-domain-model.md` §2 says "a pause adds nothing", the plan that a paused play "grows by nothing".
Fix: when both samples are paused and the position moved further than the clock, it was a jump: add 0. One case.

### 4. correctness · low · `api/src/constellate/spotify_tokens.py:98` — a failure of the token endpoint is not handled as `fetch` promises
Proof: at a renewal, a 503 ends the run after one request, where a 503 from the player is only a missed sample; a 429 with `Retry-After: 600` stores no `not_before`, so the next run asks again in five minutes. In the sign-in, no network at the exchange is a traceback: `main` catches `RuntimeError` only.
Fix: let `_ask` raise the `HTTPError`; `access_token` turns only `invalid_grant` into its message, `fetch`'s one handler does the rest, and `main` catches `HTTPError` and `OSError`. This also removes the search for a word in an error's text at line 54.

### 5. correctness · low · `api/tests/test_spotify_poller.py:141` — two one-line breaks of the rule pass the whole file
Proof: `CROSSFADE_MS = 120_000` passes, though it makes two plays of a song restarted at 2:20; so does `moved = ran` for `moved = ran if playing else 0` at `spotify_poller.py:111`.
Fix: add `"restarted": ("100 A, 240 A, 453 B", [(100, 353)], 0)`, which passes today and fails at 120 s. Drop the `if playing else 0`: either way the guess is off by at most one interval.

### 6. direction · low · `docs/02-domain-model.md:316` — the rule's owner describes another start than the code's
Proof: it says a play began "never before the last sample: an item found further in was resumed there". The code starts it at `timestamp`, else at the sample that found it with nothing heard. For the plan's podcast the text gives 180 s, the code 80 or 0. `timestamp` is not named there at all.
Fix: say both, in that sentence, with finding 2's allowance. Prose, because it is the statement the code is read against.

### 7. direction · low · `docs/handoffs/2026-12-23-m1-lane-4d-spotify-sampler.md:19` — the record step is not told that the roadmap becomes wrong
Proof: `docs/07-roadmap.md:51` says "Last.fm and the poller are not built, #12 and #13". The record step corrects that file from the handoffs, as Lane 5's asks it to; this one does not.
Fix: one line under "What remains open".

### 8. weight · low · `docs/reviews/m1-lane-4d/impl-backend.md:44` — the plan states no size estimate and no test-time budget
Proof: the fleet manual has the plan state both; here they are only in the coordinator's messages, and the PR's **Measured** section is still pending.
Fix: put the coordinator's budgets beside the measured numbers in the PR body.

### 9. weight · low · `api/tests/test_spotify_poller.py:157` — five phases repeat one check
Proof: of 28 one-line breaks of `_opened` and `_step`, phase 7 alone catches every one that the five phases catch, and one is caught by phase 7 only. The other four are 48 of the suite's cases and about 0.3 s.
Fix: fix the phase at 7. Of the twelve patterns, `played-through`, `skipped` and `short-jump-back` are never the only one to catch a break; they are one line each and the plainest to read, so keep them.

### 10. architecture · low · `api/src/constellate/poll.py:22` — the first command to import `repos/`, on which the standard and the check disagree
Proof: `docs/03-architecture.md` says "the commands may reach `services/`"; `scripts/check_layering.py` passes this import, and its test is named `entry_point_may_reach_any_layer`. The other commands go through `services/`.
Fix: none chosen; the caller says which of the two is meant.

**Ledger:** `seen Test matrix repeating one check — api/tests/test_spotify_poller.py:157`

**Follow-ups:** the disconnect has to clear `sources.cursor` and the token file too. The cursor holds a whole player answer (ISRC, artists, device), and `docs/02-domain-model.md` §4's "Deletable as a set" names only cache rows, observations, events and items.
