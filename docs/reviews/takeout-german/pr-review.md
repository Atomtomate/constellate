Reviewed at `bd6014fa397c`.

**Verdict:** ready — a new watch of a removed video keeps the item the log has, the other three findings of the first pass are fixed and none is undone; one sentence in `docs/02` is left to correct.

**Decisions:**
- A draft may name an item without describing it; the service finds that item or stores none, and never creates one: recorded, `docs/02` §2.
- A watch of an unnamed video belongs to the item the log already has: recorded, `docs/02` §1.
- An earlier watch that found no item stays without one when the video is named later: not written out; only the word "already" in `docs/02` §1 and a test name say it (finding 1).

**Measured:** 329 lines added of 340, review reports not counted; the fold is +85 / -66 of them. The three touched test files, three alternating runs on a busy machine: 7.8 s on the merge base, 7.7 s here, so inside the 1 s. API suite on SQLite: 421 passed, 2 skipped. The tree a merge with today's `main` gives has no conflict: 452 passed. CI is green. The PR body states neither number yet, and needs both before the flag goes up.

### 1. direction · low · `docs/02-domain-model.md:350` — "Every observation keeps the ref it named" is no longer true, and the sentence that said where the id survives is gone
Proof: `services/ingest.py:240` stores no ref when the log does not know the one a draft names. Importing the video unnamed on 1 July and named on 2 July leaves the first watch with a null item and a null `item_ref_id`; `docs/02:124` ("the item ref the source named, if any") and §3's "The same ref is the same item, always" both say otherwise. The fold also removed §1's "the `record_key` keeps the video's id", the only way to find such a watch again.
Fix: one sentence in §1: such a watch stored before the log knows the video keeps no ref and is not repaired, and its `record_key` holds the id. Prose, because the behaviour is decided and already tested; no check can tell that a sentence disagrees with it.

**Follow-ups:**
- `api/src/constellate/sources/spotify_export.py:98` has the defect this branch fixes for YouTube: a play whose URI the log knows but whose record has no title gets a null item for good. Shown with two exports of one URI, the second untitled; `main` does the same. Returning the ref with no hint is two lines, gives the second play its item, and the suite passes. `docs/02` §1's sentence on such plays changes with it. Leaning: an issue, done before the owner's Spotify export is imported, since a stored play is not repaired.
