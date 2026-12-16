Reviewed at `9c51955096bd`.

**Verdict:** not ready — seven fields of the file meant to be kept for years can disappear or be wrong with every test still passing; the code itself writes them correctly.

**Decisions:**
- One JSON line per event with its observations inside: recorded in `services/export.py`'s docstring. No header line and no format version: silent.
- Plays only Last.fm or the poller saw are left out until a Spotify export covers them: recorded, `docs/02` §4.
- A new source is exported unless its stream is added to `LIVE_STREAMS`: recorded in `exported_events`.
- Creator refs, and an item's refs that no own record names, are not in the file: silent (finding 2).
- An existing path is refused, with no option to replace it: recorded in `export.py`.
- The read is one SERIALIZABLE transaction: recorded in `events_recorded_by`.

**Measured:** package +172 net of 250, tests +245 of 300, docs +1. API suite on SQLite: 351 passed, 2 skipped in 6.4 s of 8 s; `test_export.py` alone 0.31 s, its slowest test 0.08 s. CI is green on this head, Postgres included (353 passed, so the isolation test ran). The 20,000-play export was rerun: 2.3 s, two runs byte-identical.

### 1. correctness · medium · `api/tests/test_export.py:145` — no test fails when a documented field of the file is dropped or wrong
Proof: in a scratch copy, each of these left `test_export.py` green: the event's `service` written as null, its `duration_basis` removed, the item's `id` removed, a creator's `id` removed, an observation's `started_at` removed, its `duration_ms` and `duration_basis` removed together. Line 154 (`set(first) == set(second)`) cannot fail, since one literal builds both lines. Nothing reads the file back yet, so a lost field would be noticed only when the copy is needed.
Fix: replace lines 145-154 with `second` compared to one complete literal dict, its ids taken from the rows, plus the whole-second `started_at` of `first`. Tried: about +26 lines, inside the test budget, and all six changes then fail. It also holds the docstring's field list to the code.

### 2. direction · low · `docs/03-architecture.md:109` — four descriptions are incomplete or wrong once this merges
Proof: `docs/03` names every command that may reach `services/` (`poll.py`, `sessions.py`, any importer) but not `export.py`; Lane 3 added its own there. `docs/07:55`'s export bullet is finished by this PR and has no done marker, which the root `CLAUDE.md` says is what tells a reader what is built. `api/CLAUDE.md:23` says "the whole log", while the command's own help says live-only plays are left out. The "Left out on purpose" list in `services/export.py:13` does not name creator refs or an item's other refs.
Fix: one phrase in each. Prose, because the sentences are what is wrong.

### 3. weight · low · `api/src/constellate/export.py:23` — the command configures a log it never writes
Proof: no module it reaches takes a logger (only `api/errors.py`, `poll.py` and `sources/spotify_export.py` do), and with the call removed the tests stay green. Its one effect is the stub at `test_export.py:35`. `sessions.py` does without it: Lane 3's review removed the same call (`3de24be`).
Fix: delete lines 17 and 23, and stub `configure_logging` on the importer alone. Two lines net, and the next command will copy whichever shape it finds.

**Ledger:**
- `+ Rule with no failing test — a documented rule whose code can be changed with the suite still green; also proposed by the passes on Lanes 2b and 4a — api/tests/test_export.py:145`
- `+ Logging set up where nothing logs — a command calls configure_logging() but reaches no logger; removed once in Lane 3 — api/src/constellate/export.py:23`

**Follow-ups:**
- `.gitignore` covers neither an export file nor Spotify's zip, this repository is public, and `api/CLAUDE.md` says to run every command from `api/`. `python -m constellate.export log.jsonl` there leaves the owner's listening history one `git add -A` from being published. Ignore `*.jsonl` and `*.zip`; no tracked file has either ending.

**What carried it:** removing one field at a time in a scratch copy and running the tests; that is how finding 1 appeared.

**After the pass:** the commit that carries this report folds findings 1 to 3 as their Fix lines give them. It changes no behaviour: a test, four phrases, and a logging call that reached nothing. Each field of the file was then left out once and a test seen to fail. It earns no second pass (the session).
