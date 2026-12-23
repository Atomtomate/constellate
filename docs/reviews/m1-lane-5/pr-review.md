Reviewed at `eea70dd11669`.

**Verdict:** not ready — the code does what the plan asks and no wrong result was found, but one of the four required tests is missing, the docs a reader opens first do not know the command, and one assumption about YouTube's answer is unrecorded.

**Decisions:**
- The key travels in the `X-Goog-Api-Key` header: recorded, `sources/youtube_data_api.py`.
- Without a key the command deletes, logs and exits 0: recorded, the docstring of `enrich.py`.
- Deleting covers every source's rows and runs before, and apart from, the fetch: recorded, `services/enrich.py`.
- `P0D`, or a length the column cannot hold, is a found row with no length, asked again after 25 days: recorded, the docstring of `_length_ms` and the handoff.
- An id the answer leaves out is gone, and any HTTP error fails the run: silent where `docs/01-data-sources-youtube.md` leaves it open (finding 3).
- The package's first outbound call uses the standard library's `urllib`: silent; it agrees with `api/CLAUDE.md`, "Adding a dependency".

**Measured:** +559 / -24 against 450, 24% over: package +285, tests +248, docs +26. API suite in CI at this head: 438 passed in 9.07 s on SQLite, 440 in 33.22 s on Postgres. `main` at `380541d`: 422 in 10.90 s and 424 in 48.63 s. So CI shows no overrun of the 3 s. The brief's 12.64 s and 60.41 s are from a run without #56's tests, and runs of 407 to 409 tests span 30 to 47 s on Postgres; use this head's numbers in the PR. `tests/test_enrich.py` alone, locally: 4.0 to 4.9 s, of which the one process test is 1.9 to 3.5 s. Ruff, the layering check and the docs check pass.

### 1. correctness · medium · `api/tests/conftest.py:35` — no test holds the guard that keeps the owner's real key out of the suite, the fourth failure the brief asked to be tested
Proof: in a scratch copy with that line deleted and an invented key in `api/.env`, the whole suite passes (438). The PR body states the guard as a fact.
Fix: a test in `tests/test_enrich.py` that writes `CONSTELLATE_YOUTUBE_API_KEY=real` to `tmp_path / ".env"` and asserts `not Settings(_env_file=tmp_path / ".env").youtube_api_key`. Tried: three lines, passes on this head, fails with the guard deleted.

### 2. direction · medium · `api/CLAUDE.md:24` — the pages a reader opens first do not know the new command, setting or protocol
Proof: `api/CLAUDE.md` lists every other command (lines 18 to 25) and all seven other settings (lines 35 to 50), but neither `python -m constellate.enrich` nor `CONSTELLATE_YOUTUBE_API_KEY`. `sources/__init__.py:4` says each adapter gives a draft event and is reached "only through the `SourceAdapter` protocol", and `src/constellate/CLAUDE.md:21` calls `SourceAdapter` the seam; both are false for `YoutubeDataApi`. `docs/07-roadmap.md:56` says "lengths are not fetched yet". Neither the PR nor the handoff names any of them.
Fix: correct `sources/__init__.py` here. Edit the two `CLAUDE.md` files, or put the text in the PR body for the coordinator if the edit is refused. List `docs/07` in the handoff for the record close. Prose, because no check knows which command a page should name.

### 3. direction · medium · `api/src/constellate/sources/youtube_data_api.py:75` — the code assumes a removed video is left out of the answer, which the source document says is not verified, and the other answer would stall the job for good
Proof: `docs/01-data-sources-youtube.md:263` says such videos come back as the `videoNotFound` error or are left out, "not verified which". With a fake that answers 404 `videoNotFound` for a call holding one removed id, three runs each asked for the first 50 ids, failed, and never asked for the 51st. `refs_due` gives the same order every day, so no video after that call would get a length and rows behind it would be deleted at 30 days.
Fix: the handoff's open list says the coordinator's first real call must include a removed video's id beside a live one, and that the result goes into `docs/01` §4. If it is a 404, `lookup` has to ask that call's ids one by one. Prose, because only a real answer can settle it; a fake would only repeat the assumption.

### 4. weight · low · `api/tests/test_enrich.py:231` — a process is started to test a logger's name, which the same process can test
Proof: it is most of the file's time, and each later command (Last.fm, the Spotify poller) would copy it, as this one copied `tests/test_poll.py:27`. It also always runs on a SQLite file, so the Postgres pass learns nothing from it.
Fix: `runpy.run_module("constellate.enrich", run_name="__main__")` inside `pytest.raises(SystemExit)`, with the `youtube` and `log` fixtures and `constellate.db.SessionLocal` and `constellate.logging_config.configure_logging` patched. Tried: 0.01 s, and it fails when the logger is named by `__name__`. With finding 1's test added, the file runs in 2.7 s and is 3 lines shorter.

### 5. weight · low · `api/src/constellate/services/sources.py:7` — what can go without losing a case is about ten lines, so 450 is not reachable by cutting tests
Proof: "its facts reach the cache, never the log" is `docs/03-architecture.md`'s and `domain/draft.py:92`'s, and is written again at `services/sources.py:7` and `:46`, `services/enrich.py:3` and `sources/youtube_data_api.py:4`. The `no_length` counter (`services/enrich.py:40`, `:58`) was not asked for, and deleting line 58 passes all 16 tests. The duration case `(None, None)` ends in the same `except` as `("soon", None)`.
Fix: keep the sentence at `services/sources.py:46` and drop the other three; drop the counter and the case. Give the four required failures as the reason for the overrun in the PR's Measured section.

### 6. correctness · low · `api/src/constellate/sources/youtube_data_api.py:60` — nothing tests a refusal whose body is not JSON, the usual form of a 502 or 503
Proof: with `ValueError` removed from that `except`, all 16 tests pass, and an HTML 503 is then shown as `JSONDecodeError (text withheld)` instead of `HTTP 503`.
Fix: in `test_a_row_over_30_days_is_deleted_with_no_key_and_while_youtube_is_down`, raise `HTTPError("", 503, "", {}, io.BytesIO(b"<html>"))` in place of `TimeoutError()` and assert `"HTTP 503" in log.text` when the key is set. Tried: one more line, and it fails on that break.

**Ledger:**
- `seen Slow test by construction — api/tests/test_enrich.py:231`
- `seen Rule told at several sites — api/src/constellate/services/sources.py:7`

**Follow-ups:**
- `services/enrich.py:52` stores only `facts.payload`, while `_store_catalogue` (`services/ingest.py:437`) adds `isrc` and `artists`. Spotify's `GET /tracks` through `enrich` would lose the ISRC its merge needs, so that half starts by making the two one function.
- `_owned_source`, `RunSummary` and `MAX_ERROR_CHARS` in `services/ingest.py` now serve two services; give them a public home once no open lane edits that file.
