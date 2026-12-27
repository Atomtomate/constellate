# The projects

Layer 2, 2026-12-27. Which projects there are and where each one says what it is. What a project
holds, offers and uses is in its own `ROLE.md`; this page only lists them and keeps notes for those
still to be designed. Up: [the general design](general.md).

## With a repository of their own

| Project | State | Its role |
|---|---|---|
| Events: events, the calendar, to-dos | First service built | [`constellate-events`](https://github.com/Atomtomate/constellate-events) |
| Music | Set up | [`constellate-music`](https://github.com/Atomtomate/constellate-music) |
| Contacts | Set up | Its own repository |
| Health | Being set up. Its data is kept by the program, never in the repository (the owner, 2026-12-27) | [`constellate-health`](https://github.com/Atomtomate/constellate-health), none yet |
| App framework, and the exchange | Set up; the contract for importers is built | [`constellate-framework`](https://github.com/Atomtomate/constellate-framework) |
| Knowledge base: collector, collection and the list of ids | Being set up | [`constellate-knowledge`](https://github.com/Atomtomate/constellate-knowledge), none yet; its notes are below |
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
| Knowledge base: collector, collection and the list of ids | One application (the owner, 2026-12-27). The way in for whatever they find; the place of their collection, with what they say about its entries; and the list of all things and their ids | Two paths, collecting and displaying, which may end up as one interface. Bookmarks become part of it. Display likely with a notes tool and a custom frontend (the owner, 2026-12-26). The list of ids is the part other projects need first |
| Sports | Parked | May be folded into Health. An idea: it lets a chosen group of contacts know about a planned session (the owner, 2026-12-26) |

## Open questions

| Question | Note |
|---|---|
| The knowledge base and the notes tool would both hold the items | One of them has to own them |
| Where Music gets its data on artists, albums and songs | It collects them on its own, with importers built on the framework's contract (the owner, 2026-12-27). From which sources is worked out there |
| What the running projects expose, and to whom | Decided in each project |
