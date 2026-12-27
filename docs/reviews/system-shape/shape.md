# The system's shape

> **Before [ADR-0007](../../adr/0007-separate-apps-over-a-broker.md)** (2026-12-27). What leads now is
> [the general design](../../design/general.md). The picture, what the core offers, who holds what
> and the rules below no longer do. The topics' roles and the open questions are still read, where
> the general design does not answer them.

*2026-12-25. The plan that [ADR-0006](../../adr/0006-a-core-with-topic-services.md) decides, for
the sessions that build from it. The ADR holds the decisions, who made each one, and the reasons;
this file holds what the core offers, the topics, the first slice and the one list of open
questions. The owner's answers are paraphrased; what this session derived is marked "proposed".*

## The picture

```
  client program (PC, Android)    hand-over page (token)    calendar apps (feed, token)
            |                              |                          ^
  ==========+==============================+==========================+=================
       front door: one address; until sign-in it refuses all but health and the public parts
  ======================+==========================================================+=====
   core program (Kotlin, Ktor; one process)        |                               |
   | addresses, links | suggestions | calendar feed | hand-over | search | health  |
   | small topics running inside, each with tables no other topic reads           |
  -----------------------+----------------+------------------+---------------------+-----
                         |                |                  |                     |
                  a topic service   board game tracker   history files    workers, AI agents
                  (any language)    (existing)           (today's api/)   (any language)
          each: requests over a committed OpenAPI contract; its own data on the one Postgres
```

## What the core offers

| Capability | What it does | Asked for by | Built |
|---|---|---|---|
| Addresses | `constellate:<id>`, the id alone; the core knows which part holds it | every topic | with the first topic |
| Links | Between addresses, with the owner's reason; a gone target shows as gone | Video games, Contacts, Events, Knowledge | with the first topic |
| Health | `GET <base>/health` on every service; Software projects shows them | Software projects | the skeleton |
| Suggestions | What background work finds waits for the owner to accept or dismiss | Music, Events, Hardware | later |
| Calendar feed | Dates of the topics let into it by name, as one iCalendar feed under a token | Events, Contacts, Music | later |
| Background work | A scheduler for watchers, scrapers and AI agents in any language | Music, Hardware, Health | later |
| Search | Across every topic | every topic | later |
| Hand-over | A read-only page under a token, content chosen for one or more people | Music, YouTube | later |
| Files | Photos, receipts, e-books: stored, or pointed to where a tool keeps them | Travel, Hardware, Books | later |

Sign-in joins the core later, as one session for everything (the owner, 2026-12-25).

**Who holds what**, so no noun has two owners:

- **A suggestion** is held by the core: the source that found it, the address it is about, what it
  proposes, and whether the owner accepted or dismissed it. On acceptance the core asks the topic
  concerned to act.
- **An occasion**, a dated thing such as a concert, is held by the topic it belongs to, Events for
  a concert; what a dated entry is, is Q-G's.
- **A feed entry** is held by nobody: the core builds the feed on each request from the dates the
  topics let into it answer when asked.

One path, to show the mechanism: a worker finds a concert by one of the owner's artists and stores
a suggestion in the core; the client program shows it; the owner accepts; the core asks Events to
record the concert; the calendar app fetches the feed, the core asks Events for its dates, and the
concert is in the owner's calendar. No broadcast is needed on this path (ADR-0006, point 14).

## Topics and their roles

From the owner's answers of 2026-12-25; "—" where they named nothing yet.

| Topic | For | By itself | Outside |
|---|---|---|---|
| Music | Artists first, added by Share; parts handed over | New releases and concerts of the owner's artists | music services |
| YouTube | A curated library; parts handed over | Little; maybe summaries | — |
| Video games | Games played, own tools for them, upcoming games, friends | Friends who play, release dates | the community site joins |
| Games | Board games; pen-and-paper campaigns | — | the tracker becomes the service |
| Books | Books read, with a summary; owned e-books and audiobooks | — | an existing e-book library |
| TV series | Not started | — | — |
| Websites | Bookmarks with notes, categories, communities | — | export to the browser |
| Events | Confirmed events, and suggestions | Suggestions from Music, Sports and more | a calendar app reads the feed |
| Travel | Past and upcoming trips, itinerary, photos | — | photos in several places |
| Hardware | Owned devices with support, warranty, receipts; a watch list | Reviews and price development | — |
| Sports | The owner's own results | — | a smartwatch, later |
| Health | Studies kept up to date | AI agents find studies | public study sources |
| Contacts | How to reach people, birthdays, reminders to get in touch | Pulled from where contacts live, later | the phone, messengers, platforms |
| Software projects | Sum-up, timeline, the agents' desk, previews, monitoring | — | the project tooling, with actions |
| Knowledge | A notes vault, overlapping YouTube, Books, Websites | — | the vault's own tool |
| Personal web page | A public page of the owner's | — | hosted elsewhere today |

## What survives of #88 and #89

| Kept | Not kept |
|---|---|
| Logic apart from drawing in the client, so a look can be replaced | A backend whose purpose is one page of summaries and a search |
| One ordered list: topics with an instrument first, the rest drawers | The front page as the centre of the system |
| An empty topic answers with an empty result, never an error | A website as the only client; the speed budgets, measured in a browser |

## The first slice

The skeleton alone, on the development machine until Q-E is answered. Its plan and code come in
a pull request of their own, which reports its measured lines and test time against these
figures.

| Piece | Kind | Lines, code + tests | Test time | Done when |
|---|---|---|---|---|
| Skeleton: core, front door, containers, health | program, first step | about 150 + 100 | under 10 s, build included | The front door answers the core's health, and a test from outside finds every other route refused |

What comes after it is settled with the first topic (the open list below).

## Rules for the pieces to come

Each rule goes into the plan of the piece that first needs it, with its test.

| Rule | Test | Piece |
|---|---|---|
| A topic registers an id with the core before it saves the thing, and may repeat the call; an id registered and never saved shows as gone | The core refuses the registration, and the topic has saved nothing | Addresses |
| The core declares the interfaces it calls (accept a suggestion, give dates) and topics implement them; the build refuses an import from the core into a topic, the list of topics excepted | A core module that imports a topic does not build | The first piece in which the core calls a topic |
| If a topic let into the feed does not answer, the whole feed answers with an error, so the calendar app keeps its last copy | Stop one topic, fetch the feed, get the error and not a shorter feed | The calendar feed |
| A link whose target is gone shows it as gone | Delete a target, read the link, see it marked gone | Links |

## Open questions, the one list

| Question | About | When |
|---|---|---|
| The server (Q-E) | Which machine, and whether the stack fits: measured so far, 90 MiB for the core and 13 MiB for the front door | Before anything moves off the development machine |
| The way in | How the owner's devices reach the private parts until sign-in exists; the owner leans to a private network (2026-12-25) | With Q-E |
| The first topic | Which topic comes first, Music the leaning; where its first screen is built, and whether addresses, links and a worker in another language come with it; the coordinator leans to all three coming with it | After the skeleton |
| The broker | Which product | With the first topic that announces something |
| The calendar feed | Its first dates | With Events |
| A dated entry (Q-G) | What an occasion is | Before any calendar piece |
| Playing now, Spotify | Against "nothing recorded" and "no Spotify app" | With Music |
| Offline copies of videos | Against "not a download tool" | With YouTube |
| Suggestions in the calendar | Or only confirmed events | With Events |
| Photos | Stored, or pointed to | With Travel |
| An existing e-book library | How Books works with it | With Books |
| Films | No topic yet | Later |
| Personal web page | Hosted beside, or fed by Constellate | When it moves |
| Sign-in | One session for everything | Much later |
