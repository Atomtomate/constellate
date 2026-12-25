# Checks: what the build holds

*Rests on no open decision. The budgets are those of the [stack plan](../front-page-plan/stack.md),
§5.*

## What it owns and what it must not know

It owns the proof that the other parts keep their promises: the import rules, the properties of the
layout, what every skin owes, and the budgets. It must not know how a part is built inside. It reads
file names, imports, the contract and the finished page, so a redrawn desk changes no check.

## The pattern

**Fitness functions**, the usual name for automated tests of an architecture's promises, which this
repository already has in `check_layering.py` and `src/layering.test.ts`: extend those two and add
no third of the kind. **One contract test over all implementations** covers the skins. The budgets
are **a table that one script reads**.

Set aside: Lighthouse, which measures loading and neither hover nor resize; comparing screenshots,
which would fail on each change of the look, and the look is going to change; a lint plugin for the
import rules, since the existing test does it in a line per rule.

## The interfaces

```ts
// web/perf/budgets.ts: the only place a number stands
export const WIDTHS = [[390, 844], [1200, 900], [1920, 1080], [3440, 1440]] as const;
export const TIMINGS = [          // ms; the build fails at twice the budget
  { name: "hover, p95 frame", budget: { 1: 20, 4: 33 } },          // by CPU slowdown
  { name: "resize within a scene, longest frame", budget: { 1: 50 } },
  { name: "resize within a scene, script per step", budget: { 1: 4 } },
  { name: "resize across scenes, the step", budget: { 1: 100, 4: 200 } },
  { name: "search, echo to hits", budget: { 1: 150 } },            // step two
  { name: "first paint", budget: { 4: 1000 } },
];
export const LIMITS = { scriptKb: 130, texturesKb: 400, elements: 3000, textPx: 12 };  // hard
```

```
npm run check:size    after the build: compressed script and 1x textures in dist/, none inlined
npm run perf          the finished page in Chromium; prints a table for the Measured section
```

`web/perf/fixtures.ts` holds the API's answers, invented, typed by the generated schema, so a
changed contract breaks the build here and not the measurement. Node runs the TypeScript itself.

## What is checked, and where

| Promise | Check | Step |
|---|---|---|
| `lib/` has no React | `src/layering.test.ts`, one rule | 1 |
| No skin or instrument imports another skin or instrument | the same, one rule | 1 |
| No SVG or CSS filter in a skin or an instrument | the same, one rule | 1 |
| No colour literal in an instrument | the same, one rule | 2 |
| Every skin sets every name in `TOKENS`; an instrument reads no other | `skins.test.tsx` | 1 |
| Every topic placed once; more room, never fewer | `lib/plan.test.ts` | 1 |
| Each skin shows the search, every place and drawer, in tab order | `skins.test.tsx` | 1 |
| One topic's data renders its place only | `FrontPage.test.tsx`, React's Profiler | 2 |
| Script and textures within their limits, no texture inlined | `npm run check:size` | 1 |
| No sideways scroll from 320 to 3840; no text under 12 px; elements | `npm run perf`, hard | 1 |
| Hover, resize, first paint | `npm run perf`, fails at twice the budget | 1 |
| Every glance is 200 on an empty database | `api/tests/`, from the contract's paths | 2 |
| No topic reads the log | `scripts/check_layering.py`, one rule | 2 |
| Contract and generated client are current | exists | |

The ban on filters is wider than the stack plan's "nothing that repaints": no check can tell what
repaints, and the whole ban costs nothing, because shadows are baked or gradients.

**The rule for the log.** From `services/topics.py`, follow the imports inside `services/` and
`repos/`. No module reached may import one of the log's repos, which are the eight that exist today
but `auth`, listed in the check. It comes in step two, with the first topic that has a service.

## Where they run

`check:size` joins `web.yml` and the `web` area of `scripts/gates.py`, so the push hook runs it.
`perf` is a step of `web.yml` only: it takes most of a minute and its timings mean little on a busy
machine. `scripts/tests/test_checks.py` allows that, since it asks only that what the hook runs is
also in the workflow. The existing "Build" step stays before both.

The browser: `playwright-core` as the one new development dependency, driving the Chrome that
GitHub's machine brings along (`channel: "chrome"`), so nothing is downloaded. A variable names
another browser where there is none, as in a cloud session. The lane confirms both on its first run;
if the runner has no Chrome, `playwright install chromium` is one more line in the workflow.

## The file map

```
web/perf/budgets.ts  fixtures.ts  measure.ts  size.ts     -> src/api/schema (types only)
web/src/layering.test.ts   lib/plan.test.ts   routes/FrontPage.test.tsx
web/src/routes/frontPage/skins.test.tsx                    -> SKINS
```

Nothing under `src/` imports `perf/`. `tsconfig.node.json` includes it, so the build checks its
types.

## How it is extended

- **A new skin or scene:** nothing; the tests read `SKINS`.
- **A new instrument:** its answer in `fixtures.ts`. The rules find its files by themselves.
- **A new topic in the API:** nothing; the test reads the contract.
- **A new budget:** one line in `budgets.ts`, and the probe that measures it.

## How it is tested

Each new rule in the two layering checks gets a case that breaks it, as the present ones have: a
rule that never fired proves nothing. For the performance script the proof is done once, in the pull
request: with a blur filter put on the frames by hand it has to go red, and the text says so. `perf`
is to finish within 60 seconds. A trial with eight runs of hover and resize took 35 here.

## How big

Step one: `web/perf/` 230 lines, new rules and their cases 60, `skins.test.tsx` 50, the workflow 8.
Step two: 90 lines, of them 40 in `check_layering.py` and its tests.

## Questions for the owner

None.
