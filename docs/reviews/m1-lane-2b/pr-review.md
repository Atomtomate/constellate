Reviewed at `084cdb880e31`.

**Verdict:** not ready — all eight findings of the first pass are closed, but nothing tests that the new move leaves a Spotify URI's ref alone, and in two narrow cases a scrobble's item still depends on row order or on the poller.

**Decisions:**
- A name ref moves to the export's item when a scrobble is re-sourced, and only exported items are name matches: recorded, `docs/02` §3.
- Looped short plays can all be refused until the next export: recorded, `docs/02` §4.
- A track whose scrobbles are all newer than the export keeps its stand-in: silent, in the review brief only (finding 4).
- The export's credits replace the item's, whoever set them: silent (finding 5).
- A role in which the export gives a credit with no ref is left alone: recorded in a docstring, untested (finding 1).
- An item's `detail` is text to text, so a draft with a null label is a rejected record: recorded in `ItemHint`'s docstring.

**Measured:** whole PR: package +509 of 450 (13% over, under the stop at 540), tests +567 of 700. API suite on SQLite: 308 passed, 1 skipped, 5.4 to 5.5 s here and 6.2 s in CI, over the 5 s budget. `test_ingest.py` is 0.9 s of it; the slowest test is `main`'s password hash, 0.57 s. CI is green on this head, Postgres included (309 passed, 34 s). The PR body must give the reason for both overruns.

### 1. correctness · medium · `api/src/constellate/services/ingest.py:251` — no test fails when a poller's URI ref is moved like a name ref, which merges two Spotify items on a name
Proof: with `if r.namespace == NAME_REF_NAMESPACE` removed, the whole suite stays green. Poller plays of `t2` on days 0 and 40, then an export of `t1` on day 0 with the same title: the two items become one. `docs/02` §3: "no two Spotify items are ever merged on a name".
The same holds for `if c.role not in unnamed` at line 360, the rule for a credit with no ref.
Fix: one test each. The case above must leave two items; a poller play and then an export of the same URI whose credit has no ref must leave the same creator row. Both were tried: they pass here and fail with the condition removed.

### 2. correctness · low · `api/src/constellate/services/ingest.py:201` — the name ref moves while the batch is half stored, so the order of the rows decides
Proof: scrobbles on days 0 and 40, then one export batch with `t1` on day 0 and `t2` on day 20, same title and artist: day 40 goes to `t1`. With the export first, or with the early scrobble on `t2`'s play, day 40 stays on the stand-in. The accepted limit is a second item exported later; here both are in one file. The existing test avoids it by exporting `t2` first, in its own batch.
Fix: collect the moves in the loop and make them after it, once every observation of the batch is stored. Tried with finding 3's: all three orders agree, about 7 lines net for both, 308 tests pass. Test: the case above in both orders.

### 3. correctness · low · `api/src/constellate/services/ingest.py:262` — a name ref can move to an item of another name, and only when the poller ran
Proof: a poller play of `t1` and a scrobble, both "Song", share an event; the export calls `t1` "Song - Remaster". The "Song" name ref moves to it, and so do later "Song" scrobbles, even when the same export holds another URI titled "Song". Without the poller the ref stays on its stand-in. `docs/02` §3 asks for "the same title and album artist", §4 that no event's item depends on the poller. `_item_by_name` is asked with the export's name, never the scrobble's.
Fix: in `_resource`, return only name refs whose observation passes `same_play` against the export's play. Test: the later scrobble's item, with and without the poller play.

### 4. direction · low · `docs/02-domain-model.md:338` — "a track's totals do not depend on which source came first" is untrue for a case the branch accepts
Proof: a scrobble on day 40, then an export covering only day 0: day 40 and every later scrobble stay on the stand-in. With the export first they are on its item. This is any track first scrobbled between the export's last day and its import, so the first import will show it.
Fix: say so in that sentence: until an export covers one of the track's scrobbles, they stay on the stand-in. Prose, because the behaviour is accepted and the sentence is what is wrong.

### 5. direction · low · `api/src/constellate/repos/items.py:109` — the next export play deletes a credit the owner set by hand
Proof: an item's album artist re-pointed by hand to a second "Band", then a new export play of the track: the owner's credit and that creator are both deleted. Before the fold the credit stayed, with the export's beside it. `docs/02` §3: "the owner can correct that by hand, because an item–creator link the owner sets is the owner's own record". `item_creator` has no column saying who set a credit.
Fix: one sentence in `docs/02` §3 that an export replaces such a credit until a credit records who set it, and an issue for that column. Prose, because new columns are outside this PR and nothing writes an owner's credit yet.

**Ledger:**
- `+ Rule with no failing test — a documented rule whose code can be removed with the suite still green; six in the first pass, two here — api/src/constellate/services/ingest.py:251`

**What carried it:** removing each new condition alone in a scratch copy and running the two test files; three of fourteen removals stayed green, and two of those are finding 1.

**After the pass:** the commit that carries this report folds findings 1 to 5 as their Fix lines give them, each code fix with the test named there, and each test was seen to fail with its condition taken out. The code is the remedy this pass tried against the suite, and CI runs it on Postgres, so it earns no third pass (the session).
