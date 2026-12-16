Reviewed at `2e1e8d79f0f0`.

**Verdict:** not ready — the first pass's findings are folded and hold, but an English history with one community post in it now ends `partial` at every import, so its Sources card never shows a success.

**Decisions:**
- A record of an unknown form is rejected and its run is `partial`: recorded in `UnknownForm` and in `docs/02` §2.
- A record with neither title nor URL is stored as a watch with no item: silent; `docs/02` §1 covers a generic title, not a missing one.
- An import whose every file was known leaves one `ok` run with the number of files: recorded in `docs/02` §1.
- One warning per cause with the first index, where each rejected record had its own: recorded in `iter_batches`.
- The YouTube re-offer assertion stays: sound. With that command's callback emptied, it is the test that fails.

**Measured:** this range, package +135 / -124 and tests +85 / -53. Branch, package net +272 (budget +390), tests +339 / -3 (budget +490), fixture 62 lines. API suite on SQLite: 393 passed, 2 skipped in 7.1 s of 9 s. CI is green on this head. 21 breaks of the new and moved rules each failed a test.

### 1. correctness · medium · `api/src/constellate/sources/youtube_takeout.py:88` — community posts, ordinary rows of an English history, are rejected as an unknown form, so the import can never end `ok`
Proof: I ran the command twice over each of three public English histories. The two that hold a post (`Viewed …`, a `youtube.com/post/` URL) printed `partial; new 3, rejected 1, dropped ad 2` and `partial; new 36, rejected 2`, the same again as duplicates the second time, with "Last success" never; the second reject is `Used Shorts creation tools`. The third, with no such row, gave `ok`, then `already imported`. The files: `watch-history.json` in `yutotakano/youtube-takeout-json-to-watchmarker`, `docs/fixtures/watch-history.json` in `vaaibhavmishra/ytmusic-stats`. No watch is lost, but the hash never recognises the file, the re-offer run never appears, and a real reject looks like any other day.
Fix: these are no plays, which `iter_batches` already lets a parser say: before the verb check, return `"post"` for a title starting `Viewed ` and `"app use"` for `Used `, from one small table. The verb and not the URL, since a deleted post has none. Tried: 5 package lines; both files give `ok`, then `already imported`, and the adapter's tests pass.
Test: a history with a watch, a post, a post without a URL and a `Used` row ends `ok; new 1` with the three dropped by reason.

### 2. weight · low · `api/src/constellate/importers/youtube_takeout.py:5` — the fold of the first pass's finding 4 put a new copied rule in the docstring it cleaned
Proof: "rejected, and the same file is read again once the parser knows them" is `UnknownForm`'s docstring (`api/src/constellate/sources/records.py:24`) almost word for word, and the comment at `api/src/constellate/sources/youtube_takeout.py:22` says half of it a third time.
Fix: end the command's sentence at "It reads an English account's history", and let the comment say only where another language's forms are added. About 2 lines net; every later importer would copy it.

**Ledger:**
- `seen Rule told at several sites — api/src/constellate/importers/youtube_takeout.py:5`

**Follow-ups:**
- `docs/01-data-sources-youtube.md` §2, "What is in it, and how to tell it apart", lists ads and removed videos but neither posts nor `Used …` rows. The two files above are the source.
- PR #52's `web/src/routes/Sources.tsx` says "An import is a run per file", which this branch makes untrue for an import of known files. Whichever merges second corrects it.

**What carried it:** running the branch's own command over public English Takeout files, where the first pass had looked at a German one.

**After the pass:** the commit that carries this report folds both findings as their Fix lines give them: two rows of one table, dropped by reason the way an ad is, and a docstring cut. The change was tried by this pass, each part of it was then broken and a test seen to fail, so it earns no third pass (the session).
