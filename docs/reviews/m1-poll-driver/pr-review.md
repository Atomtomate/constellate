Reviewed at `03268c374fb6`.

**Verdict:** ready — the four findings of the first pass are fixed and none is undone; what is left is one missing test case and two sentences, and folding them needs no third pass.

**Decisions:**
- The command takes source names, and the scheduler has one task per interval: recorded, `docs/03-architecture.md`.
- A name no source has refuses the whole run with exit 2: recorded, the docstring of `poll.py`.
- An adapter that cannot be built leaves a failed run: recorded, `_Guarded`.
- A source is registered as its class and the names of its settings: recorded, the comment on `SOURCES`.
- An empty setting counts as not set: silent, stated only in this review's brief (finding 1).

**Measured:** whole branch, package +89 / -11 (net +78, budget +225), tests +188 / -6 (net +182, budget +275). API suite in CI: 7.31 s on SQLite (budget 10 s) and 41.77 s on Postgres at `7514458`; 13.82 s and 63.24 s at this head, whose only change since is `docs/03-architecture.md`, so the difference is the runner's. The thirteen runs of 2026-12-16 span 7.2 to 12.1 s. `tests/test_poll.py` alone: 16 passed in 3.0 s. Ruff, the layering check and the docs check pass.

### 1. correctness · low · `api/src/constellate/poll.py:68` — that an empty setting switches a source off is held by no test and written nowhere in the branch
Proof: in a scratch copy, `getattr(settings, name) is None` in place of `not getattr(settings, name)` passes all 16 tests. With it, `CONSTELLATE_<KEY>=` in `.env` runs the source with an empty key and leaves a failed run at every firing.
Fix: run `test_a_source_lacking_a_setting_names_it_leaves_no_row_and_is_no_failure` with `password_hash` as `None` and as `SecretStr("")`. Tried: the new case fails on that break and passes on this head.

### 2. direction · low · `api/src/constellate/poll.py:10` — two sentences are false once a task names its sources
Proof: the docstring says the command "exits 0 so the scheduling infrastructure can be wired up before sources exist", but `docs/03-architecture.md:32` now has each task name its sources, and `python -m constellate.poll lastfm-scrobbles` exits 2 on this head. `docs/03-architecture.md:36` still says the sampler "makes each run a bounded sampling run"; a daily pull's run no longer is one.
Fix: the docstring says that until a source is registered the bare command exits 0 and any name exits 2; `docs/03` says "makes its own run". The replacement text for `api/src/constellate/CLAUDE.md` in the PR body repeats the first sentence. Prose, because refusing the name is right and only the sentences are wrong.

**Follow-ups:**
- The PR body's last bullet for the next lane (`tests/test_poll.py` reads `api/.env`, so pass the settings as empty) is false since `7514458`; drop it when the body is finished.
- Issue #14 still describes one task fired every few minutes; it needs a comment that there is one task per interval, each naming its sources.

**After the pass:** both findings were folded as proposed. The skip test also runs with an empty setting, and fails when only a missing one counts. The docstring says that until a source is registered the command exits 0 without a name and 2 with any, and `docs/03` that the sampler makes its own run a bounded one. That is one test case and three sentences, with no change to what the code does, so there is no third pass. The PR body no longer has the false bullet, and it tells #14's lane about the tasks; the comment on the issue is left to the coordinator.
