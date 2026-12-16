Reviewed at `7623b33dccd5`.

**Verdict:** not ready — a play with no URI is stored twice once Spotify changes any field of its record, one damaged file in the zip loses all the others, and nothing tests the creator mapping the Last.fm tail will rely on.

**Decisions:**
- A play with no recognised URI is keyed on `ts` and a digest of the whole record: recorded in `_record_key`, where `docs/02` §2 leaves it (finding 1).
- A URI with no title gives an event with no item: silent in `docs/02` (finding 4).
- Every key starting with `ip_addr` is stripped, not the one field ADR-0003 names: silent (finding 4).
- Podcast shows and audiobook titles share the creator ref namespace `spotify:show-name`: silent in `docs/02` (finding 4).
- File importers are entry points under `importers/`: recorded, `docs/03` and the overlay's ownership rule.
- Batches of 500, sorted within a file, files in name order: recorded in the code.
- A partial run exits 0, a failed file exits 1 and does not stop the rest: recorded in the tests; the second half does not hold (finding 2).

**Measured:** package +304 net of 400, tests +260 of 600, fixtures 12 lines. API suite on SQLite: 343 passed, 1 skipped in 6.9 s of 8 s; the slowest new test is 0.08 s. CI is green on this head, Postgres included.

### 1. correctness · medium · `api/src/constellate/sources/spotify_export.py:133` — a re-requested export stores a play with no URI again whenever any field of its record has changed
Proof: one such play, then the same play with `offline_timestamp` in milliseconds, then with a `username` field: three events, each `ok; new 1`, and its measured time counted three times. ADR-0003: "a re-requested export produces the key its first copy had". `docs/01` §1 reports that `username` and the user agent have gone from newer exports.
The docstring's defence, that a key too fine can be recomputed from `raw`, needs a re-key and an event merge nobody has written. Changing the key is free only until the first real import.
Fix: digest a fixed tuple of fields that tell two plays in one second apart (`ms_played`, `platform`, `conn_country`, `reason_start`, `reason_end`, the names and URIs as sent). Test: the pair above is `duplicate 1`. Tried with the first five: the test fails on this head and passes with it, and the fixture's two same-second plays stay two.

### 2. correctness · medium · `api/src/constellate/importers/spotify_export.py:57` — one damaged file in the zip stops every file after it, and can end the command in a traceback
Proof: three files in a zip, the first damaged: nothing is stored from the two good ones. A bad checksum prints `e.zip: unreadable (BadZipFile)`, naming no file; damaged compressed data raises `zlib.error` and an encrypted zip `RuntimeError`, neither of which line 97 catches. The read happens inside the generator, outside the per-file `try`; an unreadable file in a folder takes the same path.
Fix: yield `(name, read)` with `read` a callable, and call it inside the per-file `try`; the size cap becomes an error raised there and the `None` branch goes. Tried: +2 lines net, all tests pass. Test: a zip whose first member is damaged exits 1, names that member and stores the other two.

### 3. correctness · medium · `api/tests/test_spotify_export.py:77` — no test fails when the creator's role, ref namespace or name key is wrong
Proof: `CreatorRole.ALBUM_ARTIST` to `ARTIST`, `spotify:artist-name` to `spotify:artist`, `spotify:show-name` to `spotify:show` and `name_key(name)` to `name`, all four at once: 343 passed. Each of the first, second and fourth alone makes a later scrobble of an exported track a second item, because `services/ingest.py:329` finds the item by exactly those three.
Fix: compare each creator's `(name, kind, role)` in `PLAYS`, which `GET /events` already returns, and add one test that imports a track and then ingests a Last.fm draft of the same title and artist: one item.

### 4. direction · low · `docs/02-domain-model.md:154` — the domain model does not say three things the importer now stores or drops
Proof: the creator-ref list lacks `spotify:show-name`, which `docs/handoffs/2026-10-11-m1-plan-round.md` says it gains when this lane lands. §1 says an event's item is "null only when no observation names one", but a URI with no title gives null, and stays null when a later file carries the title, since that record is a duplicate. ADR-0003 calls `ip_addr` "the one field of a record not kept", while the code strips the prefix, and replacing the prefix with the exact name leaves the suite green.
Fix: `ip_addr_decrypted` in one fixture record, which makes the strip testable; then one sentence each in §1 (the namespace, the untitled URI) and §8 (the prefix). Prose for those, because the sentences are what is wrong.

### 5. correctness · low · `api/tests/test_spotify_export.py:58` — every test that runs the command leaves a log handler on a closed stream
Proof: after the suite the `constellate` logger has 31 handlers, 30 of them closed; one warning logged after that writes 30 "Logging error" tracebacks, 157 KB, to stderr. `configure_logging`'s docstring says it is not idempotent because no process calls it twice. This file runs last today; the next importer's tests would run after it and copy it.
Fix: stub `command.configure_logging` in the `_store` fixture, one line (tried: 31 handlers become 1), and name the importers beside `main.py` and `poll.main()` in that docstring.

### 6. weight · low · `api/src/constellate/sources/spotify_export.py:149` — checks, a field and test cases that change nothing when removed
Proof: each removed with the suite green. `DraftEvent` already refuses an `ms_played` out of range (lines 149-150); `fromisoformat` already raises `TypeError` for a `ts` that is not text (115-116); a JSON key is always text, so `str(k)` is `k` (151); nothing reads `SpotifyExportFile.name` (171). Of the 15 bad records, four repeat a neighbour's reason: no `ts`, no `ms_played`, `ms_played` as text, and `[GOOD]`.
Fix: delete them, and the second paragraph of `sources/__init__.py`, which repeats its first and is stale at the next adapter. About 12 lines net, and the next importer will copy this shape.

**Ledger:**
- `+ Rule with no failing test — a documented rule whose code can be changed with the suite still green; also proposed by Lane 2b's pass — api/tests/test_spotify_export.py:77`
- `+ Once-per-process setup run per test — a test calls an entry point's main() in-process and its global setup piles up — api/tests/test_spotify_export.py:58`
- `seen Code that cannot run — api/src/constellate/sources/spotify_export.py:149`
- `seen Test matrix repeating one check — api/tests/test_spotify_export.py:124`

**Follow-ups:**
- #15's real import: no count says how many plays were stored with no item (`api/src/constellate/services/ingest.py:92`). Three `spotify:video:` plays print `ok; new 3`, so a URI form the table does not know would pass unseen. Query for it on the first import.
- Lane 4b needs the same zip, folder or file reader and per-file loop (`api/src/constellate/importers/spotify_export.py:41`): its plan should say what it reuses rather than copy about 60 lines.

**Friction:** the session scratchpad still held an earlier review's working copy under the name this one chose, `rv`, and this pass copied over it before noticing; the results above were rerun in a fresh copy.

**What carried it:** changing one mapped value at a time in a scratch copy and running the suite; that is how finding 3 and the `ip_addr` half of finding 4 appeared.

**After the pass:** the commit that carries this report folds findings 1 to 6 as their Fix lines give them. The two code fixes are the ones this pass tried; finding 1's field list adds the URIs its Fix line names and leaves the names out, since Spotify renames them. Each rule was then broken once and a test seen to fail, and CI runs the suite on Postgres, so it earns no second pass (the session).
