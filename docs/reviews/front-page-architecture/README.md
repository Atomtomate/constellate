# The front page: one architecture plan per part

*2026-12-25. Built on the [stack plan](../front-page-plan/stack.md), whose §7 records the owner's
decisions; the one still open, a star's size, touches one field of [instruments](instruments.md).*

| Part | Pattern | Step one, code + tests |
|---|---|---|
| [backend](backend.md) | a registry of topics; search as a strategy; read models | 70 + 35 |
| [client data](client-data.md) | gateway, query hooks, presentation models, containers | 45 |
| [layout](layout.md) | a pure first-fit function in the owner's order; a registry | 115 + 90 |
| [skins](skins.md) | strategy by width, composition by props, CSS design tokens | 325 + 50 |
| [instruments](instruments.md) | presentational components; a typed factory | none |
| [checks](checks.md) | fitness functions in the two existing checks; a budget table | 300 |
| *together* | *step two adds about 700 + 300* | *555 + 475* |

**Changes to the brief's cut and to the stack plan.** No `search.md`: the search is a protocol and a
route in [backend](backend.md), a hook and a box in [client data](client-data.md), and shares
nothing else. A slot has no rectangle, since `plan` never reads one. The furniture is HTML with CSS
backgrounds rather than SVG, on a measurement in [skins](skins.md). Tokens are CSS custom properties
rather than a React context. The plain skin is in a test file.

## Which way the parts depend

```
api:  routers -> services/topics.py -> services/music.py, search.py -> repos -> models
        | api/openapi.json, then web/src/api/schema.d.ts
web:  routes/FrontPage.tsx, routes/frontPage/  the one place skins and instruments meet
        -> hooks/  useTopics, useMusicGlance, useSearch, useScene  -> api/client
        -> components/skins/*, components/instruments/*, GlanceState, SearchBox
        -> lib/    plan, musicView, tokens, topicPath: pure, read by all of the above
```

## What they share

A topic's `key` is the one identifier: in the contract, the registry, the paths and a slot kept for
a topic. A *glance* is what a topic says of itself; a *scene* a skin's fixed picture for a range of
widths, made of *slots*; a *place* a slot with an instrument in it; a *drawer* a topic with no
place. Errors are the envelope of `docs/03`, `ApiError`, `GlanceState` in each place and
`ErrorNotice` above the room. Each check reads a list rather than naming cases (the contract's
paths, `SKINS`, `TOKENS`, the files under `src/`), so a new part is covered once it joins its list.

## The order to build, and what `impl-director` needs

Step one, on no new tables: `GET /topics` and the contract; `plan`, `useScene`, the registries,
`FrontPage` and the topic route; the phone skin, then the desk skin, with the checks from the first
skin's first commit. Step two waits on #74's rewrite and on decision 1: tables, glance and search,
then view model, hook, search box and star glass.

`impl-director` takes the file maps, each plan's size as the bound a review holds the code to, and
the owners from `.claude/agents.local.md`: `impl-backend` routers and services, `impl-database` the
music tables, `impl-frontend` all of `web/`. The rule in `scripts/check_layering.py`, the steps in
`web.yml` and `gates.py`, and `web/CLAUDE.md` and `web/README.md` (the phone is no longer the only
target) are no specialist's, so its brief names who writes them.

## Questions for the owner

Which topics the list starts with ([backend](backend.md); recommended: the sketch's). Whether an
empty topic is drawn empty or is a drawer ([layout](layout.md); drawn empty). The baker's language
([skins](skins.md); Python, never run by the build). Near entries in another topic
([instruments](instruments.md); left to the artist's page).
