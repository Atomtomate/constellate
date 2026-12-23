Reviewed at `4877d9a248d6`.

**Verdict:** not ready — no input was found that gives a wrong result; five low findings remain, three of them weight, which blocks by rule, and each is a few lines to fold.

**Decisions:**
- A body over 4 KiB is a 413 `invalid_request`, from a middleware of the project's own and not FastAPI's `max_body_size`: recorded, `docs/03-architecture.md` and `api/body_limit.py`. The reason holds: on a scratch app the framework's limiter answered a declared length in `text/plain` without `X-Request-ID`.
- Two password checks at one time, a further one refused and not queued, as a 409 `conflict`: the number and the refusal are in a code comment, the status only in the PR body (finding 1).
- `conflict` now also means "under way": recorded, `docs/03-architecture.md`'s table and `services/errors.py`.
- `no-store` on what an endpoint behind the session returns: recorded, `docs/03-architecture.md`.
- `CONSTELLATE_TIMEZONE` is `UTC` or a name with a slash: recorded, `config.py` and `api/CLAUDE.md`.
- `hash-password` refuses a control character: recorded, the code and its message.

**Measured:** +212 / -20 against 250 lines. The ten new test cases take 0.62 s of pytest here against 1 s; the three test files touched take 2.99 s, 68 passed. The suite's own wall time is not stated (finding 3). Layering and docs checks pass; a merge with today's `origin/main` (`a753110`) has no conflict.

### 1. direction · low · `api/src/constellate/services/auth.py:71` — the limit on sign-in and its 409 are in no document a reader of the sign-in decisions opens
Proof: ADR-0004's "Revised 2026-12-16" list holds what the sign-in lane chose, down to the cookie's path, and says nothing of a limit; `docs/03-architecture.md:218`, "Bodies and caching", names the other two rules and not this one. The M1 plan had asked for another status: "login throttling, if any, as a 429, which the closed code set carries as `invalid_request`" (`docs/reviews/m1-plan/impl-frontend-plan.md`, "Needs, and what I hand on"). The departure is recorded nowhere.
Fix: one dated bullet in ADR-0004's list: two at a time, refused and not queued, 409 and why not 429. Prose, because a test already holds the behaviour and none can hold the reason.

### 2. weight · low · `api/src/constellate/api/routers/auth.py:56` — logout builds its own `Response`, so it bypasses the router's `no_store` and carries the header by hand
Proof: FastAPI merges a dependency's headers into the response it injects. In a scratch copy, logout with a `response: Response` parameter, `response.delete_cookie(...)` and `-> None` passes all of `test_auth_api.py`, the no-store walk included, and `app.openapi()` equals `api/openapi.json`. The 204 then also carries FastAPI's default `content-type`, which is harmless. `NO_STORE` has its second user only because of this line, and the next endpoint that sets a cookie would copy it.
Fix: code. Inject the response in logout, write the header inside `no_store`, and delete `NO_STORE`, its comment and the docstring's caveat (`deps.py:42-43`, `:49-50`): about eight lines fewer. The walk over the contract still names a later route that returns a `Response` of its own.

### 3. weight · low · PR body, "Measured" — the suite's wall time is missing, and the pass counts are not this head's
Proof: the root `CLAUDE.md` asks for "each touched suite's wall time beside the plan's budgets"; the table has "under 1 s" for the new tests alone. The body says 489 passed and 2 skipped on SQLite and 491 on Postgres; `pytest --collect-only` at this head collects 490, which fits the 488 and 2 the brief reports.
Fix: state the API suite's wall time on each backend and the counts of the final head, after the fold.

### 4. weight · low · `api/src/constellate/api/deps.py:42` — two reasons are written at several sites
Proof: why `no-store` is sent stands in `docs/03-architecture.md:219-220`, in the comment at `deps.py:42` and in the module docstring at `deps.py:4`. Why `CET` is refused stands in `config.py:35` and again in the docstring at `api/tests/test_read_api.py:338`.
Fix: keep `docs/03-architecture.md` for the first and `config.py` for the second; finding 2 already deletes the comment, and the test's name says what its docstring repeats.

### 5. direction · low · `docs/03-architecture.md:218` — "at most 4 KiB on every route" is not so for a route that reads no body
Proof: the limit counts in `receive`, which such a route never calls. On a scratch app with this middleware, 5000 bytes sent to a `POST` without a body parameter are a 204, and to a `GET` a 200. In today's contract only `POST /auth/login` reads one.
Fix: "A body a route reads is at most 4 KiB", and the same in the PR body. Prose, because the behaviour is right and only the sentence is too wide.

**Ledger:**
`seen Rule told at several sites — api/src/constellate/api/deps.py:42`
`seen Hand-rolled copy of what exists — api/src/constellate/api/routers/auth.py:56`

**What carried it:** the brief's line on why `max_body_size` was left. It turned a likely hand-rolled-copy finding into one probe, which confirmed the reason.
