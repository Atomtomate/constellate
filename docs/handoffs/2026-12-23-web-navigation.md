# Web: signing out, being offline, and where a link opens
**Summary:** An action taken offline answers at once with the notice, signing out clears the screen by itself, and a link opens its screen at the top.
**State:** Folded 2026-12-23 — the behaviour is in the code's docstrings and tests, and nothing is left open.

## What was done

- `web/src/queryClient.ts` holds the query client's defaults, which `App.test.tsx` now runs on too.
  A request is sent even while the browser is offline, so it fails with the notice and its Retry.
- `useSignOut` resets the session query, as `useSignIn` does.
- `SignedInLayout` scrolls to the top when a link leads to another path. Back is left to the browser.

## How it was verified

Each new test failed before its change. In Chromium at 375x812, on the built site with a scripted
API: a second visit through the same link opened at 0, Back returned to 6243 px, Sign out offline
showed the notice and stayed clickable, and a sign-out followed by a 502 left no row on screen.
That run preceded the review's fix for returning to the page offline, which the suite alone covers.

## Review pass

Four low findings, all fixed; the follow-up, a test for the 30 s `staleTime`, was taken too. The
report is `docs/reviews/web-navigation/pr-review.md`. No second pass: the code fix is one option,
which the reviewer had tried.

## Traps

- React Query switches the refetch on reconnecting off once `networkMode` is `always`, so
  `refetchOnReconnect` has to stay.
- "Load more" pressed offline is no longer carried out on reconnecting; it has to be pressed again.

## What remains open

Nothing. The boards and the checks with `--fetch` were not run: they need the PC.

## What carried it

`pr-review` read the docstring of `useSession.ts` beside the new offline mode and found the notice
that nobody had asked for.
