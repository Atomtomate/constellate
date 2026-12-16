Reviewed at `f1366e2014c2`.

**Verdict:** not ready — the sign-in code does what ADR-0004 asks and no defect lets a caller in, but the choices that ADR left to this lane are written down nowhere, and six low findings are cheap to fold.

**Decisions:**
- Config holds a scrypt hash, not the password: recorded in `api/CLAUDE.md`; silent in ADR-0004, which lists it as open.
- The cookie is `SameSite=Lax`, `Path=/`, `Secure` unless configured off: the `Secure` setting is recorded in `api/CLAUDE.md`; the rest is silent.
- A 401 carries no `WWW-Authenticate`: silent.
- A session lasts a fixed 30 days with no renewal, and expired rows go at login and by the command: the default is recorded in `api/CLAUDE.md`; no renewal is silent.
- `/auth/logout` needs a live session; `/docs` and `/openapi.json` stay open: silent.
- The command has a `hash-password` verb beyond the brief: recorded in `api/CLAUDE.md`.

**Measured:** package +413 of 600, migration included; tests +379 of 700; generated contract and types +719. API suite on SQLite: 223 tests, 3.1 s of pytest, 4.1 s wall, budget 5 s. CI is green on this head, the Postgres pass and the Alembic round trip included. The PR body states none of this yet.

### 1. direction · medium · `docs/adr/0004-sign-in-stored-sessions.md:57` — the choices ADR-0004 hands to this lane's plan are built, and the record still calls them open
Proof: "Not decided here … the sign-in lane's to state in its plan: whether config holds the password or a hash of it; the cookie's `SameSite`, `Secure` and `Path`; and whether a 401 carries a `WWW-Authenticate` challenge." The branch has no plan, and the one in the repository, `docs/reviews/m1-plan/impl-backend-plan.md`, says `SameSite=Strict`, `Path=/api` and an open logout, all three unlike the code.
Fix: a dated note under that paragraph giving each silent choice above and its reason in a clause. Prose, because the tests already pin most of the values and only prose can hold a reason.

### 2. correctness · low · `api/src/constellate/sessions.py:37` — `hash-password` accepts a password that sign-in can never accept
Proof: run with a 257-character password, the command exits 0 and prints a hash; with that hash configured, `/auth/login` answers 422 to the same password, because `LoginRequest` stops at 256 (`api/routers/auth.py:22`). The owner is locked out with a correct password.
Fix: one `PASSWORD_MAX` in `services/auth.py`, read by `LoginRequest` and enforced in `hash_password`, which raises past it; the command prints the refusal and exits 1. One test at 257.

### 3. correctness · low · `api/tests/test_sessions_command.py:31` — the `list` test passes with live and expired swapped
Proof: in a scratch copy, `row.expires_at <= now` became `> now` at `sessions.py:54`, and all 7 command tests passed: the test looks for both words anywhere in the output, and a swap still prints both. The owner would read a live session as expired.
Fix: assert on each row's own line, that the one holding `live.id` ends with `live` and the one holding `dead.id` with `expired`.

### 4. weight · low · `api/src/constellate/sessions.py:20` — the command sets up logging and never logs, and each in-process run leaks a handler
Proof: `logger` is used nowhere. Three `main(["list"])` calls took the `constellate` logger from 2 handlers to 5. With the command tests run before `test_auth_api.py`, the 500 tests print "I/O operation on closed file" tracebacks; only alphabetical order hides it today. `configure_logging`'s docstring rests on commands being tested as subprocesses, which this one is not.
Fix: delete `logger`, the `configure_logging()` call and both imports (4 lines). The rule is to configure before logging, and this command only prints.

### 5. weight · low · `api/src/constellate/services/auth.py:83` — two blocks repeat one that already exists
Proof: `sign_out` is `revoke_session` (line 94) without its return value, with one caller. `test_logout_needs_a_session` (`test_auth_api.py:132`) can fail only where the sweep at line 177 or `test_no_cookie_is_the_plain_401` fails, and every later router would copy it.
Fix: logout calls `service.revoke_session(session, current.id)`; delete `sign_out` and that test. About 11 lines.

### 6. weight · low · `api/src/constellate/api/deps.py:4` — three rules are each told at several sites
Proof: which routes are open: `main.py:37`, `deps.py:4`, `routers/auth.py:1` and `:13`. Only the hash is kept: `models/auth.py:15`, `repos/auth.py:1`, `services/auth.py:3`. Why the failures look alike: `services/auth.py:3` and, before this branch, `services/errors.py:29`.
Fix: keep `main.py`'s comment, the model's docstring and `Unauthenticated`'s; cut the others. About 6 lines, and each later router would copy the first.

### 7. direction · low · `docs/03-architecture.md:166` — three lines this change makes false
Proof: line 166 has the code in the set "now so the contract's enum does not change when sign-in arrives", and it has arrived. Lines 107-109 name the entry points as `main.py`, the poller and the importers, and `sessions.py` is none of them. `api/routers/health.py:22` says that without `RESPONSES` there the error schemas would have no reference, and the auth routers now reference them.
Fix: drop the sentence at 166, add the sessions command to the entry points, and cut the health comment. Prose, because `check_layering.py` already derives entry points and passes; only the sentences are wrong.

**Ledger:**
- `seen Rule told at several sites — api/src/constellate/api/deps.py:4, api/src/constellate/repos/auth.py:1`
- `seen Code that cannot run — api/src/constellate/sessions.py:20`
- `seen Test matrix repeating one check — api/tests/test_auth_api.py:132`

**Follow-ups:** the installed FastAPI warns that the constructor's `root_path` is deprecated (`main.py:22`, not this diff). `docs/03`'s "One origin" chose the constructor over the `--root-path` flag on purpose, so a release that removes it reopens that decision. Worth an issue.
