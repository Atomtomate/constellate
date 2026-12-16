Reviewed at `ccfeb69a9918`.

**Verdict:** not ready — a Takeout from a German account, and probably from any that is not English, stores its ads as watches for good, and after re-importing a folder the Sources screen can say "new 0" when plays were added or a file failed.

**Decisions:**
- A record of a form the parser does not know is stored, and its run is `ok`: recorded only in the adapter's docstring, against `docs/02` §2 (finding 1).
- A file offered again leaves an `ok` run with no hash and `{"new": 0, "already_imported": 1}`: recorded in `docs/02` §1 (finding 2).
- That run also moves "Last success" to the day of the re-offer: silent in the repository.
- The watch key is the instant in UTC, cut to the millisecond: recorded in `_record_key`.
- A channel needs both its id and its name to be a creator: recorded in `_channel`.
- The size cap is 256 MB for both importers: recorded in `importers/files.py`.
- The key helpers stay in the adapter, where the plan's 4b bullet wants a leaf for 4e: silent until the handoff.

**Measured:** package +371 / -110 (net +261, budget +390), tests +314 / -10 (budget +490), fixture 62 lines (budget 200). API suite on SQLite: 388 passed, 2 skipped in 7.0 s of 9 s; the slowest new test takes 0.06 s. CI is green on this head, Postgres included.

### 1. correctness · high · `api/src/constellate/sources/youtube_takeout.py:124` — a record the parser misreads is stored under an `ok` run, so fixing the parser never corrects it
Proof: I imported an invented German file: one ad, one "ads on the home page" row, one video, one `/shorts/` URL. It printed `ok; new 4`, with both ad rows stored as watches and titles like "Gutes Video angesehen". With the parser then fixed, the same file is `already imported`; a later Takeout leaves the ads and titles as they are and stores the Short a second time, because its key changed from `-@<time>` to its id. No command undoes a run. The forms are real: a Takeout sample in the public repository `hoschi/all-personal-projects` has the label "Von Google Anzeigen" and the verb at the end of the title, and its README counts 11,660 ads in 29,963 records. `--member` exists for exactly these accounts. A `search-history.json` given by mistake also prints `ok; new 5` for five searches. The warning comes after the rows are committed. `docs/02` §2 already has the mechanism: a rejected record keeps the run from `ok`, "so the file-hash check reads the same file again once the parser is fixed".
Fix: in `parse_record`, raise `ValueError` for a title without the verb, a `titleUrl` without a video id, or `details` that are not the ad label, and delete the `unknown` counter, its parameter and the warning. Tried: 19 package lines fewer; the German file stores nothing and is `partial`, and after the parser fix the same file gives `new 2, dropped ad 2`. Six existing test cases pin the storing and change with it. Test: a file of unknown forms stores nothing, then imports correctly once the parser knows them.

### 2. correctness · medium · `api/src/constellate/services/ingest.py:92` — one known file in a folder hides what the import did from the Sources screen
Proof: the screen shows only the source's last run, and files are read in name order. With `Streaming_History_Audio_0.json` grown by two plays and `Streaming_History_Video_0.json` unchanged, the last run is now `{"new": 0, "already_imported": 1}`; on `main` it was `new 2, duplicate 1`. With a bad record in the audio file the screen now says OK; on `main` it said Partial. Offering a 12-file export again writes 12 such runs, which pushes every real import out of the 10 that `/sources` returns.
Fix: record one run per command, and only when every file in it was already imported, with `already_imported` as the number of files; `ingest` itself goes back to writing nothing for a known file. Tried: about 23 package lines more, and both cases above show the right run. Test: a folder with one grown file and one known file, where `last_run` is the grown file's.

### 3. weight · low · `api/src/constellate/sources/youtube_takeout.py:35` — `_text` is a byte-identical copy of the Spotify adapter's, beside the new module made for what adapters share
Proof: `diff` of the two functions is empty (`api/src/constellate/sources/spotify_export.py:89`), and `_time` repeats the parse, offset check and UTC conversion of `_timestamp` (line 122). The two have eight call sites between them, and the Last.fm adapter reads JSON records next.
Fix: move `_text` and the instant parsing to `sources/records.py` and import them in both. About 10 lines net.

### 4. weight · low · `api/src/constellate/importers/youtube_takeout.py:4` — what moved to one owner is still told, and tested, in each importer
Proof: "recognised by its hash and adds nothing. It prints counts, never a record's content…" stands in both commands, while `import_files` now does the printing. "Not a JSON array fails the run" stands in both adapters and `iter_batches`; "Parsing is here, not in the constructor" in both adapters. The re-offer's exact counts are asserted in `test_ingest.py`, `test_spotify_export.py:122` and `test_youtube_takeout.py:99`, and only the first two can fail for different reasons.
Fix: keep the printing rule in `importers/files.py` and the array and parsing rules in `sources/records.py`, and drop the copies and the YouTube re-offer assertions. About 12 lines net; every later file importer would copy them.

**Ledger:**
- `+ Guess stored as fact — input the parser does not recognise is written as if it were read, with only a log line to say so — api/src/constellate/sources/youtube_takeout.py:124`
- `seen Hand-rolled copy of what exists — api/src/constellate/sources/youtube_takeout.py:35`
- `seen Rule told at several sites — api/src/constellate/importers/youtube_takeout.py:4`

**Follow-ups:**
- The removed video that comes back without its URL must be settled before the second Takeout or Lane 4e, not before the first import: one file cannot double itself. The repair needs no key change: treat a `-@<time>` record as delivered when a key with the same instant is stored. File it as an issue, since a scheduled Takeout would repeat it every two months.
- ADR-0003 wants each key "tested on the owner's first real export before its first backfill". The handoff should say the first real import goes into a scratch database.
- `docs/01-data-sources-youtube.md:128` speaks of stripping prefixes, and line 119 gives only the English ad label. In German the verb is a suffix and the label is translated. Ask the owner which language the account uses before the Takeout is requested.

**What carried it:** looking up a real non-English Takeout in public code, then importing that shape in a scratch copy, fixing the parser and importing again.
