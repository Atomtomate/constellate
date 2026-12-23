# `web/` — the web client

React + Vite + TypeScript (ADR-0002). How to run it, and what is in it, is `web/README.md`;
this file is the conventions a change here has to follow. Read the root `CLAUDE.md` first.

## The generated client

`src/api/schema.d.ts` is generated from `api/openapi.json` by `openapi-typescript` and
committed — never edited by hand. `npm run generate:api-types` regenerates it after the
contract changes; `npm run check:api-types` regenerates and fails on a diff, which is what CI
runs (`.github/workflows/web.yml`, triggered by `web/**` and by `api/openapi.json` itself, and
the `web` gate area in `scripts/gates.py` on push). The build order is schema, then contract,
then this client, so a change to the API surface is regenerated here in the same PR, or the
`web` build goes red without a file under `web/` having changed.

Everything typed against the contract goes through `src/api/`: `client.ts` is the one
`openapi-fetch` client every screen calls through, and `errors.ts` owns the envelope — `ErrorBody`
and `FieldError` imported *by name* from `components["schemas"]`, the request-id header from
`components["headers"]`, which is why the API keeps those as named Pydantic models and declares the
header once — and `ApiError`, which every query function throws through `unwrap`, and every 204
through `unwrapNoContent`, so a screen's error state has the envelope's `code` to switch on;
`describeError` gives the text and request id a screen shows.

## Layer rule

`routes/` calls `hooks/`; `hooks/` calls `api/`; `components/` takes props and calls neither
`hooks/` nor `routes/`, so the route fetches and the component renders. Nothing imports upward:
`api/` does not reach into `hooks/`, `routes/` or `components/`. `api/client` is imported only by
`hooks/` and `api/`, and a `queryFn` is declared only there: a route that calls the client directly
names a cache key no hook can invalidate — which is why the timeline reaches `GET /events` through
`hooks/useTimeline.ts`. A route module exports only its entry component. The shell — `main.tsx` and
`App.tsx` — routes, and imports `routes/` only, with `queryClient.ts` beside them for the cache's
defaults; a screen is a route module, so M1's screens are files under `routes/`, not components in
the shell. `lib/` is the pure section (formatting, URL filters, day grouping): it imports nothing
from `hooks/`, `routes/` or `components/`, types included, and never `api/client`; its types come
from `api/schema`.

`src/layering.test.ts` enforces the section rules at `npm test`, reading `src/` off the filesystem
so a file added later is covered without being listed, and fails on any top-level directory under
`src/` without a row in its `MAY_NOT_IMPORT` table — an empty row is still a row, recording that the
section has nothing to forbid on purpose. A new section brings its row in the same commit. The shell
has a row too, keyed `.` for the top-level files under `src/`, which forbids `hooks/`, `api/`,
`components/` and `lib/`: that the shell imports `routes/` alone is held by the test, beside the
rules that bind every file — no `api/client`, no `queryFn`. Test files are excluded from every
per-file check: a test legitimately mocks the client, and the test file says why. A check that every
directory a shallow listing finds has a file in the recursive walk guards against the loops passing
vacuously if the walk ever breaks.

A query key lives in `src/api/queryKeys.ts` as soon as a second module needs it; a key one
module both reads and invalidates stays with that module. Today that is `session` alone.

## Testing

vitest, in Node by default: `vite.config.ts` carries no `test.environment`, and there should be no
global `jsdom` — it would put every pure test (`api/`'s, the layering test) in a DOM it does not
use, a slower run and a second way for a case to pass. A component test opts into a DOM per file,
with `// @vitest-environment jsdom` as its first line, as `src/App.test.tsx` does, which renders the
real `<App/>` over a scripted `api/client`. Globals are off — every suite imports `describe`, `it`
and `expect` — so a component test also cleans up its own renders between cases.

What is worth a test: a branch no type catches, and a rule this client invented — the error
helpers' fall-through, the layer table. What is not: that a component renders, or that a prop
reaches an attribute the type already guarantees. Assert the count, not just the shape: a loop
over the elements a case found proves nothing about how many there were.

Tests are type-checked by the app project — `tsconfig.app.json` includes `src`, where they
live, with `node` types so a test that reads the filesystem compiles — so `tsc -b` and CI's
build step both see them; there is deliberately no test-only project.

CI (`web.yml`) runs `npm ci`, `npm run check:api-types`, `npm test` and `npm run build`; the
`web` gate area runs the last three from the pre-push hook when `node_modules` is present.
