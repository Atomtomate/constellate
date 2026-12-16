Reviewed at `6410b00719bc`.

**Verdict:** not ready — the schema matches the plan and CI is green on this head, but the downgrade wipes a populated log, the cursor write can silently store nothing, and two weight findings block.

**Decisions:**
- `partial` as a third run outcome: recorded, `docs/02` §1.
- Run outcome and cache status are enums in `models/`, not `domain/vocab.py`: recorded, `docs/02` §7.
- Every foreign key is RESTRICT, except what hangs off an item, ref or creator, which is CASCADE: recorded, `impl-database-plan.md`.
- `event.service` and `event.owner_id` are guarded by an ORM listener that skips an unloaded value, not by the database: recorded, PR body and `models/event.py`.
- `CONSTELLATE_OWNER_ID` is optional, and refusing to write without it is left to Lane 2b: recorded, PR body and `config.py`.
- Observation indexes on `started_at` and `ended_at` replace the plan's `(source_id, started_at)`; no per-service event index: recorded, PR body.

**Measured:** +2,349/-150, of which 1,090 under `api/tests/` and 292 the revision; the plan predates the budget rule and states no estimate. API suite, 217 tests on SQLite: 2.3 s of pytest, 3.4 s wall; no budget to set it against. CI passed on this head, Postgres pass and drift check included.

### 1. correctness · medium · `api/alembic/versions/0002_core_log.py:278` — `downgrade` drops a log that holds rows, with only a docstring against it
Proof: in a scratch copy, upgrade, store one observation, `downgrade base`: no error, only `alembic_version` left. `api/alembic/CLAUDE.md:9-10` says `drop table` "is not available" once rows exist and to "refuse and name them", while its line 36 tells the next migration's author to run that `downgrade base` by hand on the development Postgres. That is the database `config.py`'s default URL names, on the PC Q-E gives the real store.
Fix: raise at the top of `downgrade()` when `observation` has a row, naming the count, with a test that the tables survive. Tried in scratch: it refuses on one row, and the suite's empty round trip still passes.

### 2. correctness · medium · `api/src/constellate/repos/sources.py:37` — `set_cursor` writes nothing when the new cursor was edited from the loaded one
Proof: stored `{"open": {"ms": 30000}}`; `c = dict(source.cursor)`, `c["open"]["ms"] = 60000`, `set_cursor(s, source, c)`, commit, reload: still 30000. The edit also changed the old value SQLAlchemy compares with, so it sees no change. The poller's cursor is its open play (`docs/02` §2), this exact shape. `repos/items.py:48` loses an item's `detail` when the loaded dict is edited in place.
Fix: `flag_modified(source, "cursor")` after the assignment, the same in `update_item`, and one test each that edits the loaded value. Both were tried: the edits are stored and the suite passes.

### 3. weight · medium · `api/src/constellate/models/types.py:47` — `Vocabulary` and `in_list` rebuild SQLAlchemy's own `Enum`
Proof: `Enum(members, name=..., native_enum=False, create_constraint=True, length=None, values_callable=...)` reads back members, passes an unknown string on to the CHECK (`IntegrityError`, not `LookupError`), and takes its name from the convention. Swapped into a scratch copy, `models/` went from 474 to 444 lines and all 216 remaining tests passed; the Postgres DDL rendered as `VARCHAR` plus the same CHECKs (not run on a live server). This is the earlier architecture fold, and every later vocabulary column would copy it.
Fix: one `vocabulary(members, name)` helper returning that `Enum`; drop both, the seven `in_list` CHECKs and `outcome IS NULL OR` (a CHECK passes on NULL). `test_migrations.py` then compiles the CHECK text with literal binds.

### 4. weight · medium · `api/tests/test_models.py:49` — ten tests and a 19-case matrix repeat checks other tests already make
Proof: the CHECK under test is built from the same enum, so no single member can fail alone: 19 cases where 6 do. Also redundant, 61 lines: `test_models.py:108`, `:135`, `:225`, `:229`, `:318`, `:387`; `test_migrations.py:106`; `test_repos_catalogue.py:63`; `test_repos_items.py:35`; `test_repos_sources.py:50`. With these cut, each fault I injected for them (missing or extra table, dropped enum member, foreign keys off, 31-day cache, lost unique, nullable owner, lost counts) still failed a test.
Fix: delete the ten and keep one member per column. Keep `test_models.py:99`, the only test that reads a NULL outcome back, until finding 3 lands.

### 5. direction · low · `docs/02-domain-model.md:41` — #17 is claimed, but §1 never names where the schema lives, and other lines still point at what this change removed
Proof: #17 is done when "§1 names where the schema lives"; only §7 does. `docs/ideas/concert-and-release-calendar.md:309` uses "the shape `docs/02` §7 uses", now prose; `.github/workflows/api.yml:72` and `:79` cite the renamed heading "What CI checks"; `api/tests/test_domain_draft.py:1` and `:41` pin "docs/02 §7". `docs/02:564` says every CHECK is built from its enum, but the two measured-iff-duration ones are not.
Fix: one pointer line in §1 and the four corrections. Delete the `test_domain_draft.py:41` test: `test_migrations.py` now holds the enums to the literals.

### 6. weight · low · `api/src/constellate/repos/observations.py:69` — rules `docs/02` owns are restated per docstring, and two copies are already wrong
Proof: this calls re-sourcing "the one deletion of an observation outside its run"; ADR-0003 and `models/event.py:67` also allow deletion where a source's terms require it. `domain/vocab.py:3` and `models/types.py:76` name `test_models.py` as the guard on the lists, yet dropping `chapter` from the revision fails only `test_migrations.py`. The not-ok-file rule is at `models/ingest.py:18` and `:44` and `repos/sources.py:82`; the cursor's transaction at `models/ingest.py:31` and `repos/sources.py:3` and `:35`.
Fix: keep each rule at one code site with its `docs/02` section, drop the rest (about 10 lines), and name `test_migrations.py` as the guard. Prose only: no test can read a docstring's claim.

**Ledger:**
- `+ Downgrade that drops a populated table — a create-table revision whose downgrade drops rows unasked — api/alembic/versions/0002_core_log.py:278`
- `+ In-place JSON write lost — a setter assigns an edited copy of a loaded dict to an untracked JSON column and nothing is stored — api/src/constellate/repos/sources.py:37`
- `seen Hand-rolled copy of what exists — api/src/constellate/models/types.py:47`
- `seen Test matrix repeating one check — api/tests/test_models.py:49`
- `seen Rule told at several sites — api/src/constellate/repos/observations.py:69`

**Follow-ups:**
- `api/src/constellate/domain/draft.py`: `Ref` takes U+0000 (a draft with `Ref("spotify:track", "a\x00")` builds), and Postgres refuses it in `item_ref.value`. Add it to the U+0000 item already held for Lane 2b.
- Lane 2b's brief should state a size estimate and a test-time budget; the M1 plan gives no lane either.

**What carried it:** the ledger's "Hand-rolled copy of what exists" entry, at `models/types.py`: it sent me to SQLAlchemy's `Enum` source, where every behaviour `Vocabulary` documents already exists.
