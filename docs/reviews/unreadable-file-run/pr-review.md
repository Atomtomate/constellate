Reviewed at `1f8a279de4bc`.

**Verdict:** not ready — a damaged member and a file over the cap are recorded as promised, but some zips that do not open still end in a traceback with no run; the fix is small.

**Decisions:**
- An unreadable file leaves one `failed` run without a hash or counts: recorded in `record_unreadable`, and in `docs/02` §1 except for the missing hash (finding 3).
- That run's `error` names the file, which a failed run from `ingest` does not: silent.
- With no owner set, a zip that does not open ends in a traceback: silent in the repository, stated in the brief (finding 2).

**Measured:** package +71 / -23 (net +48, budget +50), tests +42 / -3 (budget +80), docs +2 / -1. API suite on SQLite: 406 passed, 2 skipped in 8.0 s of 9 s. CI is green on this head, Postgres included. Nine breaks of the new code: eight failed a test; the ninth, the length cap on `error`, guards an unbounded column.

### 1. correctness · medium · `api/src/constellate/importers/files.py:108` — a zip that fails to open with anything but `OSError` or `BadZipFile` leaves no run, only a traceback
Proof: the version byte of a member's entry set to 0xFF in the zip's table of contents raises `NotImplementedError`; one bad byte in a non-ASCII folder name, as a German Takeout has, raises `UnicodeDecodeError`. Both escape `main`, nothing of ours is printed and `/sources` is empty. Of 4,000 random one-byte changes to the table of contents of a 12-file zip, 316 stopped it opening, 37 of them this way. The catch is older than this branch; the promise that such a zip leaves a run is new.
Fix: `except Exception`, as the inner read already has. Tried: one line changed, both cases leave a `failed` run, the importer and ingest tests pass. Test: make the zip test two cases, the second with the version byte damaged.

### 2. correctness · low · `api/src/constellate/importers/files.py:111` — when the run cannot be recorded, a zip that does not open now ends in a traceback, where `main` printed one line and returned 1
Proof: owner unset and a zip with a damaged table of contents prints `export.zip: unreadable (BadZipFile)`, then `RuntimeError` escapes `main`. The brief calls this chosen, so that both entry points refuse alike, but a readable file and a damaged member each print one line and exit 1. A database that is down takes the same path.
Fix: in `iter_export_files`, when `ZipFile(path)` raises, yield `path.name` with a read that raises too, and delete the outer `try`/`except`. Tried: net 0 lines, it closes finding 1 as well, and one test changes a word (`unreadable` becomes `failed`). Its cost: an `OSError` while listing a folder is no longer caught. Test: the unset-owner test with a zip that does not open.

### 3. direction · low · `docs/02-domain-model.md:198` — the new rule sits under another decision's date, and the missing hash is not said
Proof: "or whose file could not be read at all, is `failed` *(2026-11-04, from Lane 2a's review…)*" credits this branch's rule to that review. The same paragraph says a run records "the file's hash for an import" and names one exception, the re-offer; this run is a second.
Fix: restore the old clause and add one sentence beside the re-offer's at the paragraph's end: a file that could not be read leaves a `failed` run that names it and has no hash. Prose, since no test or script can tell whose date a sentence carries.

**Follow-ups:**
- A zip cut short by a broken download is not recognised as a zip, so it is read as JSON and fails through `ingest`. Its run says `UnicodeDecodeError: 'utf-8' codec can't decode byte 0x9c in position 11` and names no file; no failed run from `ingest` names one. In an import of fifteen files the Sources screen then cannot say which one failed. Leaning: file it as an issue, to put the file's name on that run too.
- `_store`, `_reoffered` and `_unreadable` are now the same in both commands but for the adapter's class. Two commands are too few to merge them; the third file importer should do it rather than copy them.

**After the pass:** the commit that carries this report folds all three findings, 1 and 2 together by finding 2's Fix, which this pass had tried. A zip that does not open is now one file whose read fails, so it takes the path this pass reviewed, and the second path is gone. Each changed line was then broken and a test seen to fail, so it earns no second pass (the session).
