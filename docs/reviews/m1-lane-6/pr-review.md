Reviewed at `d5744ee08078`.

**Verdict:** not ready — every totals endpoint answers 500 as soon as one day, creator or item holds only plays with no cached length, which is every unenriched YouTube watch and Last.fm scrobble.

**Decisions:**
- Rankings take `limit` and carry no cursor: recorded in `docs/03-architecture.md`.
- `CONSTELLATE_TIMEZONE`, default `UTC`, travels on the read responses: recorded in the plan and `api/CLAUDE.md`.
- Weeks and months are folded in Python, not by `date_trunc`: silent (finding 4).
- `EventOut.service`, `kind` on `/totals/periods`, `RunOut.dropped` beside `counts`: silent outside the contract (finding 4).
- `last_success_at` counts `ok` runs only, so a source whose every run is `partial` never shows one: in the field's description only.
- Dates run 1900 to 2999, a period read defaults to 30 buckets back and stops at 400: in the contract's descriptions.

**Measured:** package +948 against 900, over by 5%; tests +630 against 1,100; generated contract and types the rest. API suite on SQLite: 269 tests, 4.3 s of pytest, 5.5 s wall, budget 7 s. CI is green on this head, Postgres included. The PR body states none of this yet.

### 1. correctness · high · `api/src/constellate/repos/totals.py:56` — a group whose every event lacks a length sums to NULL, and the endpoint answers 500
Proof: one `to_end` or one `start_only` event on an item with no cache row, then `GET /totals/periods`, `/totals/items` or `/totals/creators`: all six combinations return 500, `TypeError: int() argument must be … not 'NoneType'` at `_figures` (line 73). The CASE yields NULL for that row, and `SUM` over only NULLs is NULL. The cache is empty until Lane 5, and a removed video never gets a length. The one test of a missing length (`api/tests/test_repos_totals.py:43`) mixes it into a day with other plays, which hides it.
Fix: `func.coalesce(func.sum(…), 0)` inside `total()`, not in `_figures`: Postgres sorts NULL first under `DESC`, and `measured + NULL` drops the measured time from the rank. With that change in a scratch copy, the six probes and the existing totals tests pass. Add a test with a lone event of each basis per endpoint.

### 2. correctness · medium · `api/tests/test_read_api.py:165` — the default window and the `creator_id` filter can break with the suite green
Proof: three changes in a scratch copy, each leaving all 19 tests of the file passing: week and month defaults collapsed to the current bucket; `DEFAULT_BUCKETS = 1`; `creator_id` dropped on its way to the query. The month assertion is `>= 1` under a comment saying the older event is reached, and no request sends `creator_id`, which is how a ranking row links to the timeline.
Fix: seed a third event 29 days back and assert the summed `event_count`, 2 by day and 3 by week and by month; request `/events?creator_id=` beside the `item_id` assertion at line 99.

### 3. correctness · low · `api/src/constellate/api/cursor.py:29` — a hand-made cursor with a naive date before 1970 is a 500 on Windows, not a 422
Proof: the cursor for `["1900-01-01T00:00:00", "<uuid>"]` raises `OSError: [Errno 22]` from `astimezone`, which the `except` does not name; 1969 and 9999 do the same. `docs/03-architecture.md`: "a malformed one is `invalid_request`". Linux CI cannot see it; the suite's naive case uses 2026, which converts.
Fix: refuse an instant whose `utcoffset()` is None before converting it, so the host's clock rules never run; add the 1900 case to the parametrised list.

### 4. direction · low · `api/src/constellate/services/totals.py:59` — the departures from the plan and from ADR-0002's text are written down nowhere
Proof: ADR-0002 (Accepted) describes "`date_trunc` in the owner's time zone … totals by local day, week and month — done in the database", and the backend plan says "period bucketing is `date_trunc` at the zone: Postgres-only cases". The code folds weeks and months in Python. The reason is good (every total is tested on SQLite), but the repository and the PR body do not give it, nor the three contract additions listed above.
Fix: one line each, with its reason, in the PR body and the handoff, and a dated note at ADR-0002's sentence. Prose, because a test can pin the behaviour but not say why it left the plan.

### 5. weight · low · `api/tests/test_repos_timeline.py:31` — four repository tests assert again what the wire tests assert
Proof: lines 31, 45, 62 and 102 repeat `test_read_api.py:43`, `:66` and `:102`: the same five-way tie walked two at a time, the same two credits with a 3000 ms length, the same null-item and date filters. `api/tests/CLAUDE.md`: "Test through the API where the behaviour is reachable through it". Its "Duplication in tests is fine" is about setup, not a second assertion of one rule.
Fix: delete the four, about 50 lines, once finding 2 puts `creator_id` on the wire. Keep the two-role and longest-fresh-length cases, which nothing else covers. The pattern recurs in every lane that a database and a backend specialist both test.

**Ledger:** `seen Test matrix repeating one check — api/tests/test_repos_timeline.py:31`

**Follow-ups:**
- `/totals/creators` also leaves out an event whose item has no credit, and `omitted_count` does not count it. The plan defines the count as null-item events, so the code is as specified; Lane 7's wording should not promise more.
- `api/src/constellate/domain/draft.py` types `ItemHint.detail` as string to string but does not check it, and `ItemOut.detail` does: one null album stored by an importer would make `/events` answer 500 for its page. A check in `ItemHint` closes it before Lane 4a.
