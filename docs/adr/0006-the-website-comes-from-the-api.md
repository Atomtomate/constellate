# ADR-0006 — The collection's pages come from the API program

- **Status:** Proposed
- **Date:** 2026-12-23
- **Revises:** ADR-0002, its website and its contract, once accepted

## Context

ADR-0002 made the website a React project of its own, with a client generated from the committed
contract. Its reasons were that the ownership map was proven, and that a second client was coming:
an extension, or an app. Since 2026-12-23 nothing is recorded, so none is needed for that. Apps that
add an entry may still come, at M5 (Q-F). Until then the website is the only client.

The collection's screens do not exist yet, so this is the cheapest moment to ask again (Q-J in
`docs/08-open-questions.md`). Both ways were built on one backend, on invented data: share, add,
read, change, search, and a form that changes with the kind. Both were walked through in Chromium at a phone's width.

| | Pages from the API | React and the generated client |
|---|---|---|
| Hand-written lines for these screens | 431, sign-in included | 622, and 184 for the JSON endpoints they call |
| The same in characters, fairer because the pages have longer lines | 19,700 | 22,900 and 5,800 |
| Hand-written lines around them | none | 481, built already |
| Generated and locked files | none | about 7,600 lines |
| Script the phone loads | 17 lines | 91 KB, compressed |
| Programs to build and serve | one | two, behind one address |

What the numbers do not show, also tried:

- **The form that changes with the kind needs no script.** Every kind's fields are in the page and
  the chosen kind's are shown.
- **Pages alone lose a text** when the connection or the sign-in ends while saving. The 17 lines of
  script repair that: the form stays on screen, as it does in React.
- **The Share button needs the same of both**: HTTPS, a manifest, and icons, which neither trial
  had. Chrome refuses to install either without them.
- **Search while typing** and an "Undo" after a change came with React or its habits. On pages each
  is a few more lines of script, or stays out.

## Decision

**The website is pages rendered by the API program, over the same services, with a small script only
where a page alone would lose something or be slow to use. `web/` is not extended, and goes when the
record's screens go.**

- The pages call `services/`, never `repos/`. The layering check holds them to it like a router.
- The JSON API moves under a real `/api` prefix, because both now answer at one address: `/kinds`
  was a page and an endpoint at once in the trial.
- **An endpoint is written when a client that needs one exists.** An app or an extension that adds an
  entry needs one or two, over the service the page uses.

## Consequences

- One program of ours to install, start and update on the server, beside the database service, which
  runs either way; and no Node on it or in its build.
- A field added to an entry changes the table, the service and one template. It no longer passes
  through a schema, a committed contract, a generated client and a hook.
- **Two standing constraints change**: "the API is the only path to data" becomes "`services/` is
  the only path to data", and the committed contract covers the JSON endpoints that remain. "One
  language per deployable" keeps its sense; the script is part of the pages.
- **No type check reaches a template.** A misspelt name fails when the page is rendered, so each
  page needs one test that renders it.
- `impl-frontend` has nothing to own once `web/` goes; pages are `impl-backend`'s.
- **What is thrown away**: `web/`, about 2,800 hand-written lines, 1,100 of them tests. About 900
  serve only the record's timeline, totals and sources, which would go with the record anyway.
  Until then `web/` stays in the repository and is not served. The owner loses no data by it: those
  screens are empty, because the history files are not imported.
- **On acceptance** these change: the two constraints in the root `CLAUDE.md`; ADR-0002, by a dated
  note; `docs/03-architecture.md`, "The contract is the only path to data" and "One origin";
  `web/CLAUDE.md`; the ownership map in `.claude/agents.local.md`; and Q-J closes.
- A screen that lives from movement, such as a sky of stars to drag, would be a script of its own
  on one page.

**What it costs to change later.** From pages to React: the pages are thrown away and the React
screens written; tables and services stay. The other way round is the same step with more to throw
away. Either grows with every screen.

## Alternatives considered

- **Stay with React.** Sign-in, error handling and the checks exist and work, and a client apart
  from the API is ready for others. The screens themselves cost little more, so it is close. Lost
  because the website alone pays for a second program, a generated client and Node for good, while an
  app at M5 would need only the endpoints it uses, over the same services.
- **Both: pages for the collection, React for the record.** Two programs, for screens that are empty.
