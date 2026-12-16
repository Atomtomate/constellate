Reviewed at `2016e83e1edd`.

**Verdict:** not ready — one failed background `GET /me` takes a signed-in screen down, and four of the rules this PR exists for can be broken with the suite green.

**Decisions:**
- Every path but `/sign-in`, the 404 included, sits inside the guard: recorded in `web/src/App.tsx` and `web/README.md`.
- No query retries, and 30 s before a query is stale: recorded in the plan and `web/src/main.tsx`.
- A 401 on sign-out counts as signed out: recorded in `web/src/hooks/useSignOut.ts`.
- The dev proxy keeps its connections open, which the plan does not have: recorded in `web/vite.config.ts`.
- Plain classes in `index.css`, `jsdom` held at 29.1.1, no time zone from `/me`: silent (finding 8).

**Measured:** client code +364 against 450, tests +322 against 450. Web suite: 60 tests, 2.3 s wall, budget 20 s. CI is green on this head. The PR body states none of this yet.

### 1. correctness · medium · `web/src/hooks/useSession.ts:26` — one failed re-check of a live session replaces the whole screen with "Could not reach the server"
Proof: with the real hook and layout, signed in, 31 s later a focus event and one rejected `GET /me`: the screen unmounts, though the query still holds the session. Retry shows no progress, then mounts a new screen, so what was typed or scrolled is lost. A phone waking before its network does this, and `retry: false` makes one failure enough. The plan's reason for `unavailable` (line 69) is that an outage must not reach the form; it does not argue for dropping a confirmed session's screen.
Fix: decide in this order: `isUnauthenticated(query.error)` is signed out, `query.data` present is signed in, `isPending` is pending, anything else is unavailable. Same line count; the existing tests pass with it in a scratch copy. Finding 2's third case pins it.

### 2. correctness · medium · `web/src/routes/SignedInLayout.test.tsx:10` — the session wiring can be unplugged with every test passing
Proof: four changes in a scratch copy, each leaving all 60 tests green: an outage read as signed out; `watchSessionExpiry` never started; `state.from` ignored after sign-in; `/sign-in` moved inside the guard, an endless redirect. The plan promised the last case (line 81). The test mocks `useSession` and builds its own route table, so neither the hook nor `App.tsx` is under test.
Fix: one jsdom file that renders `<App/>` over a scripted `api/client`, three cases: a deep link goes to the form and back after sign-in; an outage at load is a notice and no form; a screen's 401 ends in the form, while a failed re-check keeps the screen. Written in scratch at 50 lines and 0.15 s, it fails on this branch for finding 1 and, with that fixed, on each of the first three changes; the fourth loops until the worker dies.

### 3. weight · low · `web/src/api/errors.ts:146` — `describeError` rewords two codes whose server message already says the same
Proof: the API sends "An unexpected error occurred." and "Not signed in"; the switch says "The server hit an error" and "You are not signed in". Nothing here reaches the second: `SignIn.tsx:48`, `useSignOut.ts:15` and `useSession.ts:30` each take the 401 first. Deleting both cases fails no test. The plan's `default` branch (line 59) guards against an exhaustive list, and with no list there is nothing to guard.
Fix: return the error's own message and request id, else "Could not reach the server"; merge the two tests at `errors.test.ts:67` and `:72`, which then check one path. About 10 lines go, and W3 gets no switch to extend.

### 4. weight · low · `web/src/api/sessionExpiry.test.ts:9` — the expiry tests sleep 20 ms on the real clock, five times
Proof: the file's tests take 163 ms as written and 7 ms on fake timers, with the same three passing. The seconds are small; the pattern is what W3's hook tests will copy.
Fix: `vi.useFakeTimers()` around each case, and `settle` as `vi.advanceTimersByTimeAsync(20)`.

### 5. weight · low · `web/src/hooks/useSignIn.ts:12` — five explanations are written twice
Proof: why sign-in resets, here and at `sessionMutations.test.ts:43`; the 401 on logout, at `useSignOut.ts:14` and `:22`; the phone sizes, at `web/README.md:10` and `index.css:1`; the route list, at `web/README.md:7` and `:51`, so each W3 screen edits both. `queryKeys.ts:7` lists who uses `session` and already misses `useSignIn` and `useSignOut`.
Fix: keep the first of each pair, except the route list, which stays under Routing; cut the `session` sentence in `queryKeys.ts`. About 8 lines. Prose, because no test can tell a repeated reason from a new one.

### 6. weight · low · `web/src/layering.test.ts:206` — two of the new layering cases fail only when another case already does
Proof: with the bare-import spelling removed from the shared pattern, `:190` and `:206` fail together, and the shell's `hooks` entry has its own case at `:218`. With `api` forbidden to `components`, `:210` fails together with the check on the real `components/ErrorNotice.tsx`. The plan asked for one probe per spelling (line 90).
Fix: delete `:206` and `:210`, 8 lines. W3's `lib` row would otherwise bring the same pair.

### 7. correctness · low · `web/src/index.css:74` — the narrow width never applies to the "Checking session" line
Proof: `p.narrow` at line 69 (48rem) outranks `.narrow` at line 74 (24rem) by specificity, so on a wide window the text sits at the left of a 48rem column and the form that follows in a 24rem one.
Fix: make the pending state `<main className="narrow">`, as the unavailable state is, and delete both `p.narrow` selectors.

### 8. direction · low · `web/package.json:29` — three departures from the plan are written down nowhere
Proof: plan line 92 has `*.module.css` beside the routes, and the branch uses global classes; `jsdom` sits two majors back with no reason given; the plan's `/me` carries a time zone and the contract's does not. Neither the commit message nor the PR body says so.
Fix: one line each with its reason in the PR body and the handoff. The bound on `jsdom` is 30, not 31: 30.0.0 already needs Node 24.15. Prose, because a pin cannot carry its reason in JSON.

**Ledger:**
- `+ Test beside the wiring — a test mocks the hook and rebuilds the route table it is meant to guard, so unplugging either stays green — web/src/routes/SignedInLayout.test.tsx:10`
- `seen Rule told at several sites — web/src/hooks/useSignIn.ts:12`
- `seen Code that cannot run — web/src/api/errors.ts:147`
- `seen Test matrix repeating one check — web/src/layering.test.ts:206`
- `seen Slow test by construction — web/src/api/sessionExpiry.test.ts:9`
