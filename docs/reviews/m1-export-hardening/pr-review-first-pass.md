Reviewed at `2cc426c96fe5`.

**Verdict:** not ready — a later export can still store a looped offline play twice, which is the case the places in the key were added for; the other three findings are wording.

**Decisions:**
- `ms_played` and `ts` as an instant are in the export's key, `offline_timestamp` is not, and rows of one file that share a key are told apart by place: recorded, `docs/02` §2.
- An offline play starts at the device's stamp and has no observed end: recorded, `docs/02` §2, as an inference in `docs/01` §1.
- A record that gained or lost its identifier is found by stream, start and duration: recorded, `docs/02` §2; ADR-0003 names the key alone.
- An event stored nameless keeps no item when its identifier comes: recorded as open, `docs/02` §8.
- An untitled row gets the item the log has: recorded, `docs/02` §1.
- Two plays that share a key across two files lose the second, and the identifier rule sees one batch at a time: silent, stated only in this review's brief (finding 2).

**Measured:** +427 / -127 against 400 lines, 7% over, with the reason in the PR body: source +178 / -71, tests +166 / -36, docs +83 / -20. The five touched test files: 170 passed, 1 skipped, 9.1 s wall in one run here; the caller's 5.6 s against 5.2 s of processor time is inside the 1 s and was not re-measured. The layering and docs checks pass, CI is green at this head, and a merge with today's `main` has no conflict.

### 1. correctness · medium · `api/src/constellate/services/ingest.py:290` — when one row of an offline loop gains or loses its identifier, the places of the others shift and one play is stored again as `new`
Proof: two rows with one URI, `ts` and `ms_played`, both `offline`, stamps 200 s apart. First export with row 1 nameless, second with both named: `new 1, duplicate 1`, three events, 10:03:20 twice. Losing the URI on row 1 instead: three events, 10:00:00 twice. Two nameless rows of which only the first is filled in: three events. Row 1 takes the key row 2 was stored under, so row 2 comes as `#2`, and line 290 skips the stored record at row 2's own start because its key "arrived". It needs a loop named in part; the run says `ok`, and the extra play is one `new` among a month of real ones.
Fix: code. Keep in `given` the start each key arrived with, skip a stored record only if its key arrived with its own start, and count a fresh draft as `duplicate` when a remaining record has its identifier, start and duration. Tried in a scratch copy: all three cases give two events and the touched service and adapter tests pass. Random dense re-deliveries that store a play twice fall from 255 to 41 of 800, so it narrows the fault and does not end it. Add the first two cases as tests; none today combines a place with a changed identifier.

### 2. direction · low · `docs/handoffs/2026-12-23-m1-export-hardening.md:15` — the handoff reads a `duplicate` on the first import as harmless, and it can be a lost play
Proof: it says "either means two files hold one play". Two files that each hold one play of a loop, stamps 200 s apart, give `new 1`, then `duplicate 1`, and one event: the second play is gone. The PR body has it right ("rows of two files were taken for one play"). `docs/02` §2 says places are counted in one file, and not what that costs.
Fix: say in the handoff that such a count may be a dropped play, to be looked up in the file before the import is kept, and put both accepted limits in one sentence of `docs/02` §2. Prose, because the behaviour is decided and the reader of the trial import acts on this line.

### 3. weight · low · `api/src/constellate/sources/spotify_export.py:105` — the reasons for the key, the places and the offline start are written out in the docstrings and again in `docs/02` §2
Proof: lines 105-106 repeat `docs/02:285-287`; 117-119 and 124 repeat `docs/02:247-251`; 169-171 repeat `docs/02:279-284`; `services/ingest.py:270-273` repeats `docs/02:290-297`. Finding 1's fix changes the last two rules, in both places.
Fix: each docstring says what the function returns and points at §2, about 8 lines fewer. The next adapter copies this pattern. Prose: no check can tell a restated reason from a new one.

### 4. direction · low · `docs/01-data-sources-spotify.md:344` — the table of start times still gives every exported play `ts − ms_played` and calls `ts` the end
Proof: the same document's lines 115 and 127 now say that neither holds for a row marked `offline`, and §4's table is what a reader of the matching opens.
Fix: add "offline: `offline_timestamp`" to that cell. Prose, for the same reason as finding 3.

**Ledger:** `seen Rule told at several sites — api/src/constellate/sources/spotify_export.py:105`

**Follow-ups:**
- ADR-0003 says the export's start is `ts − ms_played` and that a repeated record is dropped by its key. Both now have an exception that only `docs/02` holds. Leaning: one dated revision for the owner, together with the question in `docs/02` §8. Until then the overlay line proposed in the PR body should cite `docs/02` §2 alone for the new case.
- Any stamp from October 2008 on is believed: a row of 2026 stamped 2010-01-01 is stored as a play of 2010. No source shows such a row, so this is no finding. Leaning: one more query in the handoff's list for the trial import, the largest gaps between `raw->>'ts'` and `started_at` where `ended_at` is null.
