# The projects

Layer 2, 2026-12-27. Which projects there are and where each one says what it is. What a project
holds, offers and uses is in its own `ROLE.md`; this page only lists them and keeps notes for those
still to be designed. Up: [the general design](general.md).

## With a repository of their own

| Project | State | Its role |
|---|---|---|
| Events: events, the calendar, to-dos | First service built | [`constellate-events`](https://github.com/Atomtomate/constellate-events) |
| Music | First importer built, for artists | [`constellate-music`](https://github.com/Atomtomate/constellate-music) |
| Contacts | Set up | Its own repository |
| Health | First program built, for a list of supplements and the studies about each, with an importer on the framework's contract. Its data is kept by the program, never in the repository (the owner, 2026-12-27) | [`constellate-health`](https://github.com/Atomtomate/constellate-health) |
| App framework, and the exchange | The contract for importers is built, and two example apps talk over a real broker | [`constellate-framework`](https://github.com/Atomtomate/constellate-framework) |
| Knowledge base: collector, collection and the list of ids | Set up. An existing tool is on trial as the way in | [`constellate-knowledge`](https://github.com/Atomtomate/constellate-knowledge) |
| Observatory: the owner's projects and their health | Nothing built | [`observatory`](https://github.com/Atomtomate/observatory) |
| Board game tracker | Running; joins with its own frontends | None yet |
| Community site | Running; joins with its own pages, if the owner decides so there | None yet |

## In this repository

| Part | State | Its future |
|---|---|---|
| The core's skeleton, `core/` | Answers its health only | Whether a core remains is open |
| The history files and their web client, `api/` and `web/` | Built, resting | Stay as they are; join like any other app, if at all |

## Notes for projects still to be designed

| Project | Role | Notes for its design |
|---|---|---|
| Knowledge base | In its own `ROLE.md` | Display likely with a notes tool and a custom frontend (the owner, 2026-12-26). The list of ids is the part other projects need first |
| Pathfinder League (games, pen and paper) | Stopped (the owner, 2026-12-29), before a first version | It was to be a web page for other people too. Its repository stays as it is |
| Sports | Parked | May be folded into Health. An idea: it lets a chosen group of contacts know about a planned session (the owner, 2026-12-26) |

## Open questions

| Question | Note |
|---|---|
| The knowledge base and the notes tool would both hold the items | One of them has to own them |
| What the running projects expose, and to whom | Decided in each project |
| Whether sites that other people use share one login, or take an existing one | Each has written its own so far. To be settled before another one is planned: decision 10 prefers an existing solution (found on 2026-12-29) |
