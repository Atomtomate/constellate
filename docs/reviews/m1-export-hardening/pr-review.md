Reviewed at `28aa58d7c427`.

**Verdict:** ready — the fold ends the first report's double store and undoes none of its findings; two low findings are left, each worth single plays where two files meet.

**Decisions:**
- A stored record also answers for a row with its own identifier, start and duration, whose key moved with its place: recorded, `docs/02` §2.
- Three limits are accepted: recorded, `docs/02` §2. A fourth, the named and the unnamed row in two files, is not there (finding 2).
- A row that gains its identifier inside a loop can count as `duplicate`, not `named_later`: recorded, `docs/02` §2.

**Measured:** +453 / -128 against 400 lines, 13% over, with the reason in the PR body; of it the package +178 / -71. Five API test files (ingest, export, Takeout, draft, observations): 191 passed, 1 skipped, 4.7 s wall in one run here; the budget of 1 s more was not re-measured. The layering and docs checks pass, CI is green at this head, and a merge with today's `main` has no conflict.

### 1. correctness · low · `api/src/constellate/services/ingest.py:296` — the new match takes any stored row of one identifier, start and length for a row whose place moved, so a play with another `ts` is dropped too
Proof: two offline rows of one song, `ms_played` 200000 and `offline_timestamp` 1772359200 in both, `ts` 10:00 and 18:00, in two files: `new 1`, then `duplicate 1`, one event. `2cc426c` stored both, and so does this head when one file holds them. Places move only among rows of one `ts`, so the reason in `docs/02` §2 does not cover it, and the handoff's "still two plays" is not true here. It is a real loss only if the stamp marks when offline mode began, which the handoff still asks.
Fix: code. Let a stored key answer only if its moment, the part between `@` and `#`, is the draft's too. Tried in a scratch copy: both plays are stored, and 944 patterns of 2 and 3 rows come out as they do now. One test fails, `test_a_stored_nameless_play_answers_for_one_draft_and_never_while_it_still_comes`, because its invented keys have no `@`; they need the real form. Add the two-file case as a test.

### 2. direction · low · `docs/02-domain-model.md:302` — the list of accepted limits leaves out the named and the unnamed row in two files, and the handoff sends its reader there for it
Proof: one row with its URI and one without, same `ts` and `ms_played` 0: two events from one file, one event from two files (`duplicate 1`, or `named_later 1` the other way round). §2 limits the loss to plays "that share a key", and these two do not. Line 23 of the handoff says only "two plays alike" and cites §2; the PR body alone names the case. Whoever looks up a `duplicate` on the first import by its URI will not find the other row.
Fix: in §2's first limit, "of two plays that share a key, or of which one lacks its identifier, in two files the second is not stored". Prose, because the behaviour is decided and no check can tell a missing limit from an absent one.

**Follow-ups:**
- The PR body is behind the branch: its `Blocked:` line waits for a decision the owner took on 2026-12-23, point 4 of "Left when this was put on hold" is done, and the first pass's report is now `pr-review-first-pass.md`. Leaning: rewrite those with the Review pass section, before the PR is marked ready.
- The overlay's checklist line on `record_key` is to change in the same PR, by the overlay's own rule, and the new text is still only in the PR body. Leaning: the coordinator applies it with the merge.
