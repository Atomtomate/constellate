Reviewed at `174288c9196c`.

**Verdict:** not ready — a failed background refresh blanks the totals, the rankings stop at 50 rows without saying so, and the source ages freeze on an open page.

**Decisions:**
- The Last.fm credit leaves this PR and lands with its source: silent (finding 6).
- A "Rank by" control and `?sort=`, which the plan does not list: in `web/README.md`, the reason nowhere.
- The service filter offers Spotify and YouTube only, and drops any other service from the URL: recorded in `web/src/lib/filters.ts`.
- A half-typed date is held back until it is a real one: recorded in `web/src/components/FilterBar.tsx`.
- `Health` goes and `/` redirects to `/timeline`: recorded in the plan and the commit.

**Measured:** client code +828 against 1,100, tests +418 against 1,000. Web suite: 106 tests, 2.9 s wall, budget 20 s. The PR body states none of this yet.

### 1. correctness · medium · `web/src/routes/Totals.tsx:76` — one failed background refresh replaces the totals on screen with the error
Proof: with rows shown and the next `GET /totals/creators` rejected, the page holds only "Could not reach the server"; the same probe on `/timeline` and `/sources` keeps the rows. `:107` does the same. After 30 s any window focus refetches, so a phone waking before its network hits it: the fault W2's review fixed in `useSession.ts`.
Fix: show the notice above and the rows whenever `totals.data` is set, as `Sources.tsx:29-32` does; pin it with an `App.test.tsx` case that fails a refetch on `/totals`.

### 2. correctness · medium · `web/src/hooks/useTotals.ts:28` — the rankings are cut at 50 rows and the screen does not say so
Proof: no `limit` is sent, so the API's default of 50 applies (`api/src/constellate/api/routers/totals.py`, `limit: LimitParam = 50`). With 50 items returned the only note is "Not in this list: 2 plays that name no item", which reads as the whole of what is missing. The coordinator's constraint is that the wording promises no more than the response.
Fix: send the limit from one named constant and print "Only the top 50 are shown" when the list is that long; a test with 50 rows.

### 3. correctness · medium · `web/src/routes/Sources.tsx:23` — "5 min ago" stays on screen after a refresh hours later
Proof: `Date.now()` is read at render, and a refetch that returns the same data does not render again. Probe: last success 12:00, opened at 12:05, refetched at 20:05, still "(5 min ago)". Unchanged data is what a stopped poller returns, the case this screen exists to show. The absolute time beside it stays right.
Fix: `const now = sources.dataUpdatedAt;`, which makes each refetch render; the probe passes with that line alone. Keep the probe as the test.

### 4. correctness · medium · `web/src/routes/Timeline.tsx:39` — a failed "Load more" reports its error above the whole list
Proof: after the failure `main` holds heading, filters, notice, day sections, button, in that order. The button is below at least 50 rows, so on a phone the notice is off screen and the press seems to do nothing.
Fix: when `isFetchNextPageError`, render the notice beside the button instead; in the paging test, assert that it follows the last row.

### 5. correctness · medium · `web/src/App.test.tsx:273` — the totals can ask the wrong question or swap their figures with every test green
Proof: 13 of 15 edits in a scratch copy leave the suite passing, among them measured time showing the estimate, `bucket` and `sort` ignored, the items tab asking for creators, a filter change losing the group, `until` dropped from links, and a partial run left unmarked.
Fix: one case on `/totals?group=items&sort=plays&until=…` with four distinct figures, asserting the request, the link, the `dd` texts and a filter change, plus a `bucket` assertion in the weeks case. Written in scratch at about 30 lines, it catches 8 of the 13. Add a `partial` card to the sources case.

### 6. direction · low · `web/src/routes/SignedInLayout.tsx:46` — the Last.fm credit moves to another lane and nothing in the repository or on the board says so
Proof: `docs/reviews/m1-plan/impl-director.md`, Lane 7: "the Last.fm credit and link live here … (a rendering duty, not 4c's)". Last.fm's terms require it (`docs/02-domain-model.md` §4). Issue #12 mentions the credit, but its "Done when" does not.
Fix: add the credit and link, in the layout and on `/sources`, to #12's "Done when", and name the move in the PR body. Prose, because no source exists yet for a test to look for.

### 7. correctness · low · `web/src/routes/Totals.tsx:81` — with only an end date set, the note gives the wrong start
Proof: `/totals?until=2025-01-31` says "this list starts from 30 days back"; the API counts the 30 buckets back from `until`, so the list starts on 1 January 2025.
Fix: "starts 30 days before the end date" when `until` is set; assert both wordings.

### 8. weight · low · `web/src/lib/filters.ts:65` — `ORDER` is a second hand-kept list of the filters, for an order nothing reads
Proof: a filter added to `Filters` and `parseFilters` but not to `ORDER` compiles and never reaches the URL. The query key hashes its keys sorted, and `parseFilters` reads by name, so the order serves only its own test.
Fix: `new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== undefined))`. About 8 lines go; it compiles, and only the assertion on the order fails.

### 9. direction · low · `web/src/index.css:133` — the creator and item links on the totals are smaller than the stated touch target
Proof: `web/README.md`: "touch targets are at least 44 px". `.card h3 a` is an inline link with no height rule, about 26 px tall, and the only way from a total to its plays.
Fix: `.card h3 a { display: flex; align-items: center; min-height: 44px; }`. No test, because jsdom has no layout.

**Ledger:** `+ Error hides data still held — a screen returns on isError before looking at the data the query kept, so one failed refresh blanks it — web/src/routes/Totals.tsx:76` (second sighting; the first was `useSession.ts` in W2)

**Follow-ups:** `api/src/constellate/services/ingest.py` closes a run only on success or an exception, so a killed process leaves it open and `/sources` says "Running" until the next run starts.
