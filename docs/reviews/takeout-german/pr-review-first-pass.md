Reviewed at `c8b24501b808`.

**Verdict:** not ready — German files import as described, but a new watch of a removed video that the log already knows now loses its item, which `main` gets right; the other three findings are small.

**Decisions:**
- A history that names no known language, or two, is a failed run and stores nothing: recorded, `docs/01` §2.
- German wording with no public source is rejected, not guessed: recorded, `docs/01` §2 and the handoff.
- A video titled by its own URL is an event with no item: recorded, `docs/02` §1, but not for a video the log already has (finding 1).
- A row whose URL is a post or the site's root is dropped whatever its title says, and the run stays `ok`: recorded, `docs/01` §2 for the kinds of row, the parser for the rule.
- An empty history (`[]`) is now a failed run; on `main` it was `ok; no records`: silent, held by a test only.

**Measured:** 286 lines added of 300. `test_youtube_takeout.py` on SQLite, five alternating runs: 2.5 s on `main`, 3.1 s here, so +0.5 s of 1 s. Whole API suite: 420 passed, 2 skipped, 13.2 s. CI is green on this head. `check_layering.py` and `check_docs.py` pass.

### 1. correctness · medium · `api/src/constellate/sources/youtube_takeout.py:168` — a new watch of a video that has since been removed gets no item, even when the log already holds that video
Proof: import `Watched Good Video` of 1 July; then a later file with the same video, now titled by its URL, watched again on 20 July. `main` shows both events as "Good Video"; this branch shows the second with a null item. `docs/02` §3: "The same ref is the same item, always". A later file cannot repair it, because the `record_key` is stored. It takes an earlier import, so the owner's first Takeout is safe and the monthly ones after it are not.
Fix: let a draft carry an `item_ref` without a hint, and let `_resolve_item` return the known ref or none. Tried: about four lines in `domain/draft.py`, `services/ingest.py` and the parser; the second watch is "Good Video" again and an unknown id still has no item. Seven tests that assert the old rule change; nothing else fails. Test: the two imports above.
The brief closes `services/ingest.py`, so the caller decides: open it for this (leaning), or state the loss in `docs/02` §1 and file it to be done before the second Takeout.

### 2. direction · low · `docs/08-open-questions.md:103` — three documents still say what this branch made wrong
Proof: `docs/08` Q-D and `docs/00-vision-and-scope.md:79` say scheduled Takeout "runs up to two months late", and argue the extension's priority from it; `docs/01` §3.3 now says up to a month. `docs/02-domain-model.md:268` says a record that names no item "has no identifier to key on"; §1 now says such a key can keep the video's id. `docs/01:152`, the monthly option and the owner's schedule, has no source or mark, which that file requires of each claim.
Fix: correct the three sentences, and mark `docs/01:152` with where it comes from. Prose, since no script can tell that two sentences disagree.

### 3. correctness · low · `api/src/constellate/sources/youtube_takeout.py:51` — an English "Visited YouTube Music" row with no URL is rejected, though `docs/01` lists it as a known row that is no watch
Proof: the row as S39 gives it, title and time but no `titleUrl`, prints `partial; rejected 1`, so a file holding one never counts as imported. The form the parser does drop, with `https://music.youtube.com/`, is not in S39; the public fixtures of `bighydro/logbook` and `nessli420/aurora` show it.
Fix: add `"Visited ": "visit"` to English's `no_watch`, and cite one of those fixtures for the URL form. Tried: one line, both forms are dropped and the suite passes. Test: one more row in the posts and app-use test.

### 4. architecture · low · `api/src/constellate/sources/youtube_takeout.py:28` — a language's facts live in three places, so the handoff's "A third language is one more entry in `LANGUAGES`" is false
Proof: the ad label is in `_AD_LABELS` and the file name in the importer's `DEFAULT_MEMBERS`. With only the `LANGUAGES` entry added, the file is not found without `--member` and every ad is rejected. `docs/01` §2 also says the parser "applies only that language's forms"; both ad labels apply to every file. Each later language repeats this.
Fix: make `ad_label` and `member` fields of `Language`, and derive `DEFAULT_MEMBERS` from `LANGUAGES`. Tried: about four lines more, the suite passes, and a language without either no longer constructs.

**Follow-ups:**
- `docs/01` §7 still asks which host YouTube Music's `titleUrl` uses. S38 and a second public German history (`anders130/infra`, 13 rows, all read correctly by this parser) both show `music.youtube.com`. Leaning: note it there when the owner's file confirms it.
