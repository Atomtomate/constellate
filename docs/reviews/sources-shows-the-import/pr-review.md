Reviewed at `373cb6b0bb74`.

**Verdict:** not ready — an import with a failed file still looks healthy on `/sources`, and a password piped from Windows PowerShell can come out as the hash of another one.

**Decisions:**
- The cap on `recent_runs` is 30, where the M1 plan (`docs/reviews/m1-plan/impl-backend-plan.md:159`) said 10: recorded in `api/src/constellate/services/source_status.py`.
- A piped password is read as UTF-8 and not asked for twice: the encoding is recorded in `api/src/constellate/sessions.py`, the missing confirmation is silent.
- Counters at zero are no longer shown: recorded in `web/src/routes/Sources.tsx`.

**Measured:** code over `web/` and `api/` +84 and 2 generated lines, against 200; tests +72 against 250; README +25 against 25. Web suite 112 tests in 2.1 s against 20 s; api suite on SQLite 358 in 6.4 s against 9 s. The PR body states none of this yet.

### 1. correctness · medium · `web/src/routes/Sources.tsx:59` — an import with a failed file is not marked unless the failed file was the last one
Proof: `bad` reads `last_run` alone. With file 2 of 15 failed and file 15 ok, the card has no `failing` border, says "Last run OK" and a fresh "Last success", and the failure is the fourteenth of fifteen rows in the same plain text. The screen's plan: "a failing one must not look quiet" (`docs/reviews/m1-plan/impl-frontend-plan.md:118`).
Fix: one `isBad(run)` used by the card and by `RunRow`, which marks its own row. The contract has no import id, so the card itself cannot tell an old failure from this import's. In the new `App.test.tsx` case, assert that only the failed row carries the mark.

### 2. correctness · medium · `api/src/constellate/sessions.py:39` — a password piped from Windows PowerShell or `cmd` can print the hash of a different one, with exit 0
Proof: run here. PowerShell 5.1, the only one on this PC, pipes ASCII by default: `pässword` gave a hash that matches `p?ssword` and not `pässword`. In `cmd`, `echo s3cret | …` gave a hash that matches only `s3cret` plus a space. Sign-in then answers 401, the outcome the docstring says it prevents "whatever the console's code page".
Fix: refuse a piped line that holds a `?` or starts or ends with a space, saying to type it at the prompt instead; add both to the refusal test's cases and correct the docstring.

### 3. correctness · low · `web/src/routes/Sources.tsx:33` — a failed file says "no records", which is not what happened
Proof: a file that is not valid JSON fails before its first batch, so `ingest` stores every counter as 0 and the row reads "Failed … no records" for a file that may hold thousands. `App.test.tsx:454` pins that text.
Fix: print "no records" only when the outcome is not `failed`; the error line already says why. Change the pinned text with it.

### 4. direction · low · `README.md:33` — on the owner's PC the first command fails whenever the sibling project's database is running
Proof: both projects' `compose.yaml` publish `127.0.0.1:5432`, and this one says "only one can be up … this file is for a machine without it" (`compose.yaml:10-12`). "First run" does not mention it, so the reader meets a port error with no pointer.
Fix: one sentence: where the sibling's Postgres is running, skip that command and follow `infra/README.md`. Prose, because no check can know what else a machine runs. The README is at its budget, so trim a line elsewhere in the section.

**Follow-ups:**
- `api/src/constellate/importers/spotify_export.py:84`: a file that cannot be read (over the size cap, damaged or encrypted in the zip) fails before `ingest`, so it records no run and `/sources` never shows it.
- `README.md:55` says every PR gets a four-reviewer pass; it is one `pr-review` now. Stale before this branch.

**What carried it:** `docs/reviews/m1-plan/impl-frontend-plan.md:118`, "a failing one must not look quiet", when it turned the unmarked failed row from a preference into finding 1.
