Reviewed at `d886a903f58d`.

**Verdict:** not ready — the batch, the cursor, the lock and re-sourcing hold, but which item a scrobble belongs to depends on arrival order and on the poller, an item can end up credited to two album artists, and six documented behaviours have no test.

**Decisions:**
- No `clock`, no windows parameter, no `services/catalogue.py`; the span pad is the widest window alone; `unmatched_live` is one count with no join; a credit with no ref is not linked to an existing item: deliberate, in the review brief, not yet in the PR body.
- A name ref is settled once, when it is created, and never re-pointed: silent (finding 1).
- A track only the poller has named counts as a name match: silent (finding 2).
- Every export row that names an existing item overwrites its title and detail, and adds its credits to the old ones: the overwrite is `docs/02` §1's; the adding is silent (finding 3).
- A failed run stores the exception's class and text, cut to 300 characters: recorded in the backend plan, 2b.

**Measured:** package +411 of 450, tests +385 of 700. API suite on SQLite: 248 passed, 1 skipped, 4.2 s here and 3.5 s in CI, budget 5 s. CI is green on this head; its Postgres pass ran the lock test (249 passed, 14.2 s). The PR body states none of this yet.

### 1. correctness · medium · `api/src/constellate/services/ingest.py:284` — the same records give a play a different item depending on which arrived first
Proof: scrobbles on days 0, 40 and 41 and an export covering day 0. Export first: all three plays are on the export's item. Scrobbles of days 0 and 40 first: days 40 and 41 stay on the stand-in, because `find_ref` returns the old name ref before `_item_by_name` is asked. A track played regularly always has a scrobble newer than the export, so its totals stay split. ADR-0003: "Arrival order stops mattering".
Fix: when an export draft re-sources a scrobble, re-point that name ref to the export's item if `_item_by_name` finds exactly one, and re-resolve the ref's events. Tried in a scratch copy with finding 2's, about 25 lines in all: both orders agree, and only the two `items_of_creator` tests need the new argument. Test: the two orders above.

### 2. direction · medium · `api/src/constellate/services/ingest.py:317` — a scrobble's item depends on the poller
Proof: the export names `t1`, then a scrobble of the same title arrives: it gets `t1`. With one poller play of the relinked `t2` in between, two items match and it gets a stand-in. `docs/02` §3 points the ref at "the item an export already named [...] when exactly one did"; §4 says no event's item depends on "the Web API poller". `items_of_creator` returns every item, whoever named it.
Fix: `items_of_creator` returns only items an export observation names (an `exists` over observation and source). Test: the case above, with and without the poller play.

### 3. correctness · medium · `api/src/constellate/services/ingest.py:335` — the export's credits are added to the old ones, not put in their place
Proof: a poller play credits album artist "Band feat. X", then the export credits "Band" on the same URI: the item keeps both as album artist at position 0. Two export rows for one URI with a renamed artist do the same. A total by artist counts the play twice, and `credited_creator` picks between the two by row order. The docstring says they "replace a stand-in's".
Fix: a `repos/items.py` function that sets an item's credits for the roles the export gives and removes the others in those roles. Test: one album artist after the case above.

### 4. correctness · medium · `api/tests/test_ingest.py:34` — six documented behaviours can be broken with every test still green
Proof: each change below was made alone in a scratch copy, and the whole suite passed:
`fetch(None)` for `fetch(source.cursor)`; a batch with no cursor wiping the stored one; a live draft overwriting the export's title; the export's credits never linked; the span pad cut from 5 min to 10 s; `unmatched_live` counted on a Last.fm run.
Fix: `FakeAdapter` records the cursor it is given, and one case each. For the pad: a scrobble 4 min before the export's derived start, arriving after it, is refused.

### 5. correctness · low · `api/src/constellate/services/ingest.py:163` — live plays delivered one at a time can all be refused against one export play
Proof: the export holds two 60 s plays of a track; the poller saw four in a row. In one batch: 2 refused, 2 new. In a batch each, as the poller delivers them: 4 refused, none stored. A refusal leaves no trace, so the next draft meets the same export event again. ADR-0003 pairs "one-to-one and in order". It needs a short track looped at the export's end, and the next export restores the plays.
Fix: prose, since the rule forbids storing what a claim would need: the cost in one sentence in `docs/02` §4, and Lane 4c's brief has the first look-back yielded as one batch.

### 6. architecture · low · `api/src/constellate/services/ingest.py:48` — the name ref's namespace lives where its adapter cannot import it
Proof: the Last.fm adapter must build refs in `lastfm:track`, and `docs/03` lets `sources/` import "only `domain/` and the leaves". It would spell the string again, and a difference fails silently: `_item_by_name` is never asked and every scrobble gets a stand-in.
Fix: move `NAME_REF_NAMESPACE` to `domain/matching.py`, beside the `name_key` those refs are built with.

### 7. weight · low · `api/src/constellate/services/ingest.py:182` — two guards that can never matter
Proof: lines 182-183 note the event's item as a possible orphan, but that item is always one of its observations': `_resource` has noted it if they go, and `prune_item` keeps it if they stay. Lines 247-248 handle an event with no live observation, but an export draft only joins a Spotify event with no export observation, which holds nothing else. The tests pass with either removed.
Fix: delete both, 4 lines.

### 8. direction · low · `api/src/constellate/services/ingest.py:4` — the module docstring sends its reader to the wrong sections
Proof: it gives `docs/02` §1 and §2 as the detail on a name ref, a re-sourced play and a catalogue fact. Those rules are §3's, §4's and §4's.
Fix: name §3 and §4. Prose, because `check_docs.py` does not read docstrings and the sections it names do exist.

**Ledger:**
- `seen Code that cannot run — api/src/constellate/services/ingest.py:247`

**Follow-ups:**
- Lane 4a: yield batches of a few hundred records. Pairing compares every draft with every candidate: 4,000 export plays against 4,000 scrobbles took 50 s in one batch and 20 s in batches of 500 (SQLite), with the service lock held for each batch.
- Lane 4c: an exception's text is stored in `ingest_run.error`, which the plan's `GET /sources` serves. The adapter must not raise one that quotes a request URL holding the API key.
- Lane 6: the plan types a run's counts as `{str: int}`; `dropped` is a nested object.

**What carried it:** feeding the same few records in two orders, and with and without the poller, in a scratch copy.
