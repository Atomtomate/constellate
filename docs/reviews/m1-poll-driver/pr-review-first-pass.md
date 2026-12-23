Reviewed at `aacf7e1a35a3`.

**Verdict:** not ready — the driver does what it says, but a source whose adapter cannot be built still looks healthy on the Sources screen, and one command for every source does not fit the two cadences the documents set.

**Decisions:**
- The driver ships before any source: recorded, the coordinator's.
- An adapter's error is shown in its own words or by its type's name: recorded, in `SourceAdapter.fetch`.
- Exit 1 if any source failed, 0 for one not configured: recorded, in the PR body.
- A source whose builder fails leaves no run: silent (finding 1).
- Every firing runs every source: stated as behaviour, its conflict with the documented schedules silent (finding 2).

**Measured:** package +70 / -10 (net +60, budget +225), tests +140 / -3 (budget +275). API suite in CI on this head: 416 passed, 2 skipped in 7.17 s on SQLite (budget 10 s, `main` 7.76 s); 418 passed in 40.77 s on Postgres, inside the 30 to 56 s of the eight runs before it. The layering check and ruff pass. Eight breaks of `poll.py` in a scratch copy: six failed a test, two did not (finding 3).

### 1. correctness · medium · `api/src/constellate/poll.py:60` — a source that cannot be built leaves no run, so `GET /sources` keeps showing its last run as `ok`
Proof: in a scratch copy, one good run and then a builder that raises: exit 1, and `/sources` still says `last_run.outcome` `ok` with one run; a source that never ran is absent. ADR-0002: "A poller failing silently looks exactly like a quiet day"; `docs/02` §1 gives an unreadable file a `failed` run for the same reason. 4d's plan keeps its tokens in a file, so an unreadable one is a likely case. Nothing in the branch says a failed build is only logged.
Fix: key `SOURCES` by the adapter's class, whose `key` and `service` are class attributes in both existing adapters, and store the failure with `record_unreadable`, which exists. Tried: net +5 lines in `poll.py`, all tests pass. It also removes the second copy of the key: today a source registered under one key whose adapter has another is logged under the first and stored under the second. Call `record_unreadable` after the `except` block, not in it: with no owner set it raises, and the log would then print the original error and its secret.
Test: the "building" case of `test_a_failing_source_does_not_stop_the_next…` also asserts that B's last run is `failed`; a case with `owner_id` None asserts the secret is not in the log.

### 2. direction · medium · `api/src/constellate/poll.py:82` — every firing runs every source, but the two sources this driver is for run at different intervals
Proof: `docs/08` Q-E has the scheduler fire the poller "every few minutes, all day … with the daily jobs beside it", and ADR-0002 calls the YouTube pull "one more one-shot on the OS schedule, once a day". With both registered, YouTube is asked every few minutes, and Google refuses a second export within 24 hours (`docs/01-data-sources-youtube.md` §3.2). That is a `failed` run each time, or, if the adapter swallows it, an `ok` run each time that makes "last success" mean nothing. The sampler's minutes-long run also holds up every source after it.
Fix: decide it before #14 writes the scheduled task. Leaning: the command takes source keys, `python -m constellate.poll <key>…`, with one scheduled task per interval. The lane that registers the second source adds it with its test, since today nobody would pass it. This PR records the choice in its section for the next lane and on #14: prose, because with no source registered there is nothing a test could hold.

### 3. correctness · low · `api/tests/test_poll.py:160` — two halves of the error rule have no test
Proof: replacing the type's name with the word "failed" in `_shown` passes all 11 tests, though that name is all the owner sees of a timeout. So does `isinstance(error, RuntimeError)` for `type(error) is RuntimeError`, which would show the text of every subclass, `httpx.StreamError` among them.
Fix: make `test_a_runtime_error_reaches_sources_in_its_own_words` three cases of (raised, shown): the present one, `fails` with `RuntimeError: ValueError (text withheld)`, and a `RuntimeError` subclass whose text is withheld.

### 4. correctness · low · `api/tests/test_poll.py:78` — the `log` fixture changes the log format of every test that runs after it
Proof: pytest keeps one `caplog.handler` for the whole session and never resets its formatter. A probe test run after this file read its own `caplog.text` as our JSON. No later test reads `caplog.text` today, so nothing fails yet.
Fix: `monkeypatch.setattr(caplog.handler, "formatter", ConstellateFormatter())`, the same one line, undone after each test. Tried.
