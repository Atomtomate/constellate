Reviewed at `78964327c531`.

**Verdict:** not ready — all six first-pass findings are folded and none was undone, but the JSON-write fix reached two of the four setters that have the defect; that one low finding is all that is left.

**Decisions:**
- `0002_core_log.downgrade()` refuses once `observation` holds a row: recorded, its docstring and `api/alembic/CLAUDE.md`.
- A vocabulary column is SQLAlchemy's `Enum`, stored as `VARCHAR` with a CHECK and never a native Postgres enum: recorded, `models/types.py`.

**Measured:** +145/-215 in this range; the branch is +2,287/-158 against `origin/main`, with no estimate in the plan to set it against (first pass). API suite on SQLite: 187 tests, 2.1 s of pytest, 3.1 s wall, no budget stated. CI is green on this head, Postgres pass, round trip and drift check included.

### 1. correctness · low · `api/src/constellate/repos/catalogue.py:36` — `upsert_cache` and `finish_run` still lose an edit of the loaded JSON, the defect fixed in `set_cursor` and `update_item`
Proof: stored payload `{"album": {"name": "A"}}`; `p = dict(row.payload)`, `p["album"]["name"] = "B"`, `upsert_cache(payload=p, fetched_at=T0 + 20 days)`, commit, reload: the new `fetched_at` with the old payload, so stale catalogue data passes as fresh under the 30-day rule. `repos/sources.py:74` loses `counts` the same way. Low because nothing calls either yet and no planned caller is known to edit a loaded value.
Fix: in `models/types.py`, build `Json` on a `JSON` subclass whose `compare_values` returns `False`, so every assignment is written; drop both `flag_modified` calls, their imports and the comment that stands at two sites. No later setter then has to remember it. Tried in a scratch copy on SQLite: the suite, its drift test and a test for each of the four setters pass; Postgres was not run. Keep the two new tests and add the `upsert_cache` one.

**Ledger:**
- `seen In-place JSON write lost (proposed by the first pass) — api/src/constellate/repos/catalogue.py:36, api/src/constellate/repos/sources.py:74`

**After the pass:** the commit that carries this report folds finding 1 as its Fix line gives it, with the `upsert_cache` test. The remedy is the one this pass tried against the suite, and CI runs it on Postgres, so it earns no third pass (the session).
