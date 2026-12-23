Reviewed at `bcf35c2f3c05`.

**Verdict:** not ready — the three changes work and each is pinned by a test, but the offline one also shows an error nobody asked for, which the PR does not say; three small fixes besides.

**Decisions:**
- A request made offline is sent and fails at once, and reconnecting still refetches: recorded in `web/src/queryClient.ts`.
- Returning to the page while offline also sends requests and shows their failure: silent (finding 1).
- An action that failed offline is not carried out on reconnecting: silent for "Load more" (finding 2).
- Signing out resets the session query instead of invalidating it: recorded in `web/src/hooks/useSignOut.ts`.
- A link to another path scrolls to the top; Back and a filter do not: recorded in `web/src/routes/SignedInLayout.tsx`.
- The query client's defaults live in the shell, in `queryClient.ts`: recorded in `web/CLAUDE.md`.

**Measured:** outside tests +40 against about 200, tests +94. Web suite: 119 tests, 1.8-2.0 s by the brief and 2.0-2.3 s in this pass; 112 tests on `main`, 1.7-2.0 s and 1.8-1.9 s. No time budget was set. The PR body still holds the placeholders `SRC` and `TESTS`, and its 1.7 s is below every branch run.

### 1. correctness · low · `web/src/queryClient.ts:16` — returning to the page while offline now puts "Could not reach the server" above a list nobody touched
Proof: timeline loaded, 60 s later offline, then a focus event: 2 requests and 1 notice on this branch, 0 notices with `main`'s defaults. The rows stay and reconnecting clears it. The PR speaks of "an action taken while the browser is offline"; this is none, and it is the case `useSession.ts:14` names, a phone waking before its network.
Fix: `refetchOnWindowFocus: () => onlineManager.isOnline()` beside the reconnect line, and an `App.test.tsx` case for it. Tried in a copy: 0 requests and no notice offline, the same 2 requests online, all 119 tests and `tsc` pass.

### 2. direction · low · PR body, first bullet — "Reconnecting reloads the screen, as before" is not so for a "Load more" pressed offline
Proof: with `main`'s defaults the press waits and the next page arrives on reconnecting (`/events` with `cursor: c1`). Here reconnecting asks for the loaded page only, the notice and its Retry go, and the next page is not loaded until the reader presses again.
Fix: say it in that bullet. The behaviour fits "answers at once", so only the sentence is wrong, and no test or script can hold a PR's text.

### 3. correctness · low · `web/src/App.test.tsx:248` — the passing suite now prints "Not implemented: Window's scrollTo() method" on every run
Proof: this case clicks a link, so the layout calls jsdom's missing `scrollTo`; only the case at `:257` replaces it. `main`'s suite prints nothing. Every later case that follows a link adds a line, and a real error is harder to see among them.
Fix: move the `vi.spyOn(window, "scrollTo")` line into `beforeEach` and read it at `:258` as `vi.mocked(window.scrollTo)`. One line more; tried in a copy, the output is clean and the suite passes.

### 4. direction · low · `web/CLAUDE.md:31` — the layer rule now says that `queryClient.ts` routes and imports `routes/`
Proof: "The shell — `main.tsx`, `App.tsx` and `queryClient.ts`, the cache's defaults — routes, and imports `routes/` only"; the file imports only `@tanstack/react-query`. Line 32 is 140 columns, against the root `CLAUDE.md`'s "Wrap at 100 columns".
Fix: "The shell — `main.tsx` and `App.tsx` — routes, and imports `routes/` only; `queryClient.ts` beside them holds the cache's defaults", rewrapped. Prose, because the import half is already held by `layering.test.ts` and the rest is a description.

**Follow-ups:**
- `web/src/queryClient.ts:15`: deleting `staleTime: 30_000` leaves every test green, as it did on `main`. The suite now runs on the real defaults, so the case for finding 1 can also assert that a focus within 30 s asks nothing.

**What carried it:** the docstring of `web/src/hooks/useSession.ts`, "a phone waking before its network keeps its screen": set beside the new offline mode, it gave the focus probe that became finding 1.
