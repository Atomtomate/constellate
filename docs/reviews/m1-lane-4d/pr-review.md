Reviewed at `cb07c6a858e8`.
**Verdict:** not ready — the fix for the first report's finding 3 goes too far: a play resumed and then touched again between two idle samples now loses up to 3 min that `8e4fbd8` counted; the other nine are undone nowhere, and only finding 8, the PR body's **Measured**, is still to do.
**Decisions:**
- A position may run 5 s ahead of the clock: recorded, `docs/02-domain-model.md` §2.
- After a sample at which nothing played, a later `timestamp` beats the position: recorded, the same place.
- After a paused sample, a move that could be playing or a jump is taken for a jump: silent; the plan has the rule, neither it nor `docs/02` says that listening is lost by it.
- A 429 or 5xx at the token renewal is handled as one from the player: recorded, `spotify_tokens.py:41`.
- The source lock is taken in `services/polling.py`: recorded, the plan.

**Measured:** this range +178 / -67. Package 526 lines against "about 500" (+5 %), tests 600 (+20 %), both under a quarter. SQLite in CI 10.59 s against 9.03 s on `main`, budget +1.5 s; Postgres 65.87 s against 57.92 s at `8e4fbd8`, inside the spread the brief gives. No sleep, no network. Whole suite here: 500 passed, 3 skipped. What could go: in 25 one-line breaks, phases 61 and 122 of the podcast test (4 cases) caught nothing that phase 0 did not; nothing larger.

### 1. correctness · medium · `api/src/constellate/sources/spotify_poller.py:129` — a play resumed after a paused sample loses all it played before the last change
Proof: `0 X, 100 A, 150 A 50 paused, 160 A 50, 280 A 170 paused, 290 A 170, 333 -` through the tests' `Player` gives A 93 s; 213 were played, and `8e4fbd8` gives 213. A podcast resumed and then skipped 15 s on (`100 E 600, 150 E 650 paused, 160 E 650, 300 E 805, 700 -`) gives 470 for 590. The comment says it "can have run only since the last change"; it can have run before it too.
Fix: bound by `timestamp` only what is paused again, `room = changed_at - seen_at if changed_at and not playing else elapsed`, and past it `moved = now - changed_at if playing and changed_at else 0`. Tried in a copy: both scripts count in full (the podcast 620, its 15 s skip and the last sample included), the trial passes on seeds 11 to 13, and one test fails, `moved-and-resumed` (213 for 123).
That case and the first script look the same to a sampler, so one must be wrong. Over 300 invented histories of each kind, time wrong either way falls from 3.08 to 2.68 % with many podcasts and from 6.14 to 5.33 % with many short pauses; it rises from 4.28 to 4.32 % only where 60 % of pauses hold a jump. Add the first script as a case; if the present choice stays, `docs/02` §2 has to say what it loses.

### 2. correctness · low · `api/src/constellate/sources/spotify_poller.py:122` — no test fails when the 5 s allowance is taken out of the rule for a song starting again
Proof: `position <= elapsed and left` in place of `position <= elapsed + LAG_MS and left` passes all of `test_spotify_poller.py`. It then makes one play of 424 s of a song heard twice, where the code gives two of 212.
Fix: add to `IN_PART`: `"again-late": ("0 X, 88 A, 301 A, 514 -", {"delays": {11: 2}}, [("A", 88, 212), ("A", 302, 212)])`.

### 3. direction · low · `docs/02-domain-model.md:320` — the rule's owner does not have the new rule for a pause
Proof: it says that between two samples a play "grows by what its position moved, never by more than the clock did". Since this range that is false after a paused sample: `moved-in-a-pause` moves 90 s in 180 s and counts 0. The plan has the rule; the handoff and the module send the reader to `docs/02`.
Fix: one sentence there, worded after finding 1 is settled. Prose, because it is the statement the code is read against.

**Follow-ups:** `scripts/check_layering.py` still passes a command that imports `repos/` (its test is named `entry_point_may_reach_any_layer`), while `docs/03-architecture.md:108` says the commands may reach `services/`. This lane now follows the standard; an issue should have the check hold every command to it, or the next one repeats finding 10.
