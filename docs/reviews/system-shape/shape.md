# The system's shape

*2026-12-25. The plan that [ADR-0006](../../adr/0006-a-core-with-topic-services.md) (Proposed)
decides, for the sessions that build from it. Gathered with the owner in one conversation, topic
by topic; the owner's answers are paraphrased, and what this session reads into them is marked.*

## The picture

```
  hub program (PC, Android)   hand-over page   calendar apps   personal web page
            |                      |                ^ reads feed        |
  ==========+======================+================+====================+=====
                         front door: one address, routes each request
  ============================================+==================================
   core program (Kotlin, one process)         |
   | addresses, links | search | suggestions | scheduler | calendar feed |
   | hand-over | files | health |                                               |
   | small topics running inside, e.g. Websites, Hardware, Sports ...            |
  ----------------------------------+--------------------------------------------
          event broker: broadcasts in the CloudEvents envelope
  ------+----------------+-----------------+------------------+------------------
        |                |                 |                  |
   Music service   board game tracker   game community   history files   workers, AI agents
   (Kotlin)        (existing, Python)   site (existing)  (today's code)  (any language)
        each: requests over a committed OpenAPI contract; its own database
                       on the one Postgres server
```

## The core: what every topic would otherwise build again

Nothing was put here in advance; each line came up in several topics' answers.

| Capability | What it does | Asked for by | Built |
|---|---|---|---|
| Addresses | A permanent address for everything, `constellate:<topic>/<kind>/<id>` | every topic | first slice |
| Links | Between addresses, with the owner's reason | Games, Contacts, Events, Knowledge | first slice |
| Calendar feed | Dates from every topic, as one iCalendar feed; the calendar app reminds | Events, Contacts, Music | first slice |
| Health | Every service reports how it is doing; Software projects shows it | Software projects | first slice |
| Suggestions | What background work finds waits for the owner to accept or dismiss | Music, Events, Hardware | later |
| Background work | A scheduler for watchers, scrapers and AI agents in any language | Music, Hardware, Health | later |
| Search | Across every topic, fed by broadcasts | every topic | later |
| Hand-over | A read-only page for one or more people, content chosen for them | Music, YouTube | later |
| Files | Photos, receipts, e-books: stored, or pointed to where a tool keeps them | Travel, Hardware, Books | later |

Sign-in joins the core later, as one session for everything (the owner, 2026-12-25).

## A topic

Every topic brings the same five things, whatever it is about:

1. **Its data**, in its own database, which nothing else reads.
2. **Its interface**, an OpenAPI file it commits; clients are generated from it.
3. **Its events**, the ones it announces and the ones it listens to.
4. **What it adds to the core**: entries for search, things to link to, dates, jobs, suggestions.
5. **Its screens**, as a plug-in of the hub program, with its instrument on the desk.

A topic reaches the core only through interfaces in a contract library. The core supplies each
interface twice: as a direct call for a topic inside it, as a network call (requests and
broadcasts) for a topic on its own. Moving a topic out changes its deployment, not its code. This
is the microkernel pattern: a small core, and plug-ins that each add one capability.

| Case | Runs | Example |
|---|---|---|
| Small, and written in Kotlin | inside the core | Websites, Hardware |
| Another language | on its own | the tracker, the community site |
| Heavy or risky | on its own | a scraper, an AI agent |
| An existing tool | connected, not rewritten | an e-book library, a notes vault |

The Kotlin build refuses an import from one topic into another, or into the core's insides, so the
boundary is the compiler's rule rather than a script's. One list in the core names every topic.

## How parts talk

- **A request** ("give me this artist", "store this suggestion") goes over HTTP with JSON, against
  the callee's committed OpenAPI file.
- **A broadcast** ("an artist was added", "a release was found") goes through the broker, in the
  CloudEvents envelope; the sender never addresses a receiver.
- **Never** through another part's database, and never two languages inside one process.

One path, to show the mechanism (not a design of Music or Events): a worker finds a concert by one
of the owner's artists and stores it as a suggestion in Music; the hub shows it; the owner accepts;
Music broadcasts "concert confirmed"; Events takes the date into the calendar feed; the calendar app
reads the feed and reminds the owner.

## Presentation

| Client | For | Built as |
|---|---|---|
| Hub program | Everything the owner does; the desk; Share on the phone | PC and Android, one Kotlin code base |
| Hand-over page | What one or more people may see | A small read-only page, served by the core |
| Calendar feed | Dates from every topic | One iCalendar feed |
| Personal web page | Publications and CV, public | Moves behind the same front door, eventually |

The hub program keeps logic apart from drawing, so a look can be replaced without touching what
decides it (from #88 and #89, below).

## Languages, part by part

The yardstick, the owner's, first: how the code holds up as it grows; then responsiveness.

| Part | Language | Why |
|---|---|---|
| Core, Kotlin topics, hub program | Kotlin (the owner, 2026-12-25) | Missing values checked by the compiler; concise; Android's own language |
| Workers, AI agents, analysis | Chosen per worker; often Python | Not fixed: libraries decide, each worker stays small |
| History files | Python, as it is | Finished; joins as one service |
| Board game tracker | Its own (Python, TypeScript, Kotlin) | An existing project; joins as it is |
| Game community site, add-ons, rules parser | Their own (JavaScript, Lua, Haskell) | Existing projects; join through contracts |

For the hub, Compose Multiplatform is the leaning; Flutter is the strong second if the drawn desk
comes to matter more than one language. Kotlin services cost roughly 100 to 250 MB of memory each,
which is why small Kotlin topics run inside the core.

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
| Health | Supplements, and studies about them | AI agents find studies | public study sources |
| Contacts | How to reach people, birthdays, reminders to get in touch | Pulled from where contacts live, later | the phone, messengers, platforms |
| Software projects | Sum-up, timeline, the agents' desk, previews, monitoring | — | the project tooling, with actions |
| Knowledge | A notes vault, overlapping YouTube, Books, Websites | — | the vault's own tool |
| Personal web page | Publications and CV, public | — | hosted elsewhere today |

## What survives of #88 and #89

| Kept | Not kept |
|---|---|
| Logic apart from drawing in the client, so a look can be replaced | A backend whose purpose is one page of summaries and a search |
| The measured causes of stutter (filters that repaint, rebuilding on resize), and the speed budgets | The front page as the centre of the system |
| One ordered list: topics with an instrument first, the rest drawers | A website as the only client |
| An empty topic answers with an empty result, never an error | |

## The first slice

Each piece is one pull request, and each rests only on what ADR-0006 decides.

| Piece | Proves | Done when |
|---|---|---|
| Skeleton: core, front door, containers, health | The template every service copies | The core answers its health through the front door on the server |
| Addresses and links | The first core capability | A link between two addresses is stored and read through the contract |
| Broker and envelope, one worker in another language | Two languages through contracts | A worker's broadcast reaches the core, and the core answers its request |
| Calendar feed | The first thing the owner sees | A calendar app shows an event typed into the core |

## Open, none of which blocks the slice

| Question | About | When |
|---|---|---|
| First topic | Which topic carries the template end to end | After the skeleton |
| Playing now, Spotify | Against "nothing recorded" and "no Spotify app" | With Music |
| Offline copies of videos | Against "not a download tool" | With YouTube |
| Suggestions in the calendar | Or only confirmed events | With Events |
| Photos | Stored, or pointed to | With Travel |
| An existing e-book library | How Books works with it | With Books |
| Films | No topic yet | Later |
| Personal web page | Hosted beside, or fed by Constellate | When it moves |
| Sign-in | One session for everything | Much later |
