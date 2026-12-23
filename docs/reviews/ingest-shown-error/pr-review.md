Reviewed at `f80c092d2b16`.

**Verdict:** not ready — the wording is right in all three callers, but an import that fails on a bug or a database error now leaves no trace of where; that fix is a few lines, and the other two findings are small.

**Decisions:**
- Everything but a plain `RuntimeError` is withheld for an import too, database errors included: recorded in the PR body and the handoff.
- The stored text loses its `RuntimeError: ` prefix: recorded in the PR body.
- A file that is no JSON array is refused with a plain `RuntimeError`: recorded in both.
- The cause of a failed import is found by running it again with a debugger: in the handoff's open items only, not in the PR body (finding 1).

**Measured:** 27 lines added without tests, against about 60. API suite 14 s on SQLite and 39 s on Postgres 17, by the PR; no test-time budget was stated, and its cells are empty. The three touched test files take 6 s here, and no case spawns a process or sleeps. `record` and `api` are green in CI at this commit; `scripts/check_layering.py` and `scripts/check_docs.py` pass.

### 1. correctness · medium · `api/src/constellate/importers/files.py:108` — an import that fails on a bug or a database error says only the error's type, on the run and on the command line, and the traceback that would say where is dropped
Proof: I made `events.create_event` raise `KeyError("some_column")` during a Spotify import. On `origin/main` the run keeps "KeyError: 'some_column'"; here it keeps "KeyError (text withheld)", the command prints the same, and nothing is logged. A second run says no more. The poller logs the traceback (`poll.py:60`); the importers never did, and the run's text was the only clue. The handoff names this for database errors only; it holds for every error that is no plain `RuntimeError`.
Fix: in `import_files`, log the failure with its traceback where `store` raises, as `poll.py:60` does. `shown_error` has already made that traceback safe to log. Tried on a copy: the log names the line in `_store_batch` and not the error's text, and both importers' tests pass. Add that as a test, and drop the debugger sentence from the handoff.

### 2. correctness · low · `api/src/constellate/services/ingest.py:117` — the comment gives a reason that `from None` would also meet, and no test holds the real one
Proof: the real reason is the second write. I moved the block back into the `except` with `raise failure from None`, as `poll.py` had it: all 170 tests of ingestion, the poller and both importers pass, but when `finish_run` fails too, the log prints the withheld text. In the same case the code as it stands logs only the second error, where `origin/main` named both.
Fix: a test in `api/tests/test_poll.py` with a failing `finish_run`: the log lacks the secret and still names `ValueError`. Putting the write in a `try` with `finally: raise failure` passes it (tried on a copy). The comment then says "or a failing write below would log the withheld text as its context".

### 3. direction · low · `docs/handoffs/2026-12-23-ingest-shown-error.md:2` — "say a failure in one way" is untrue for a file that cannot be read
Proof: `importers/files.py:72` words those itself, so one command can now print "failed (BadZipFile)" for one file and "failed (JSONDecodeError (text withheld))" for the next, and the runs differ the same way. On `origin/main` the command printed the bare type for both.
Fix: `_why` returns `f"{type(error).__name__} (text withheld)"`, and the expectations in `api/tests/test_spotify_export.py` (from line 350) follow. It stays a copy of the rule, because a leaf may not import `services/`. Without that change, the handoff's title and summary have to except unreadable files.

**Follow-ups**
- `api/src/constellate/services/enrich.py:58` writes the run the same way: when that write fails too, the log does not name the first failure. The fix of finding 2 fits there as well.

**After the pass** (the session's note, not the reviewer's): two commits earn no second pass.
- `5da3862` folds the three findings, each with the fix the reviewer had tried on a copy and with a test that failed before it.
- `762bf41` merges `main` and brings four Markdown files; nothing under `api/` differs from `5da3862`.
