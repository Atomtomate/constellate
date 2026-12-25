# ADR-0006 — A core with topic services, and a language per part

- **Status:** Accepted
- **Date:** 2026-12-25
- **Accepted:** 2026-12-25, by the owner, as proposed in #90. Corrected the same day after that
  pull request's review: what the owner decided is now marked as theirs, the rest as proposed.
- **Supersedes:** [ADR-0002](0002-the-stack.md) (Consequences)

## Context

Two plans for the front page were written on 2026-12-25, a stack plan (#88) and architecture plans
(#89). Both took the backend to be what serves one page: a list of topics, one summary per topic,
a search. The owner rejected that the same day, paraphrased: it turns Constellate into an ordinary
website built from a template, a static page of decades ago, which is far from what they intended
and had said at the start. The topics will play very different roles. Contacts and events are to
be their contacts book and calendar, and so must work with existing tools or take their place;
music and YouTube will have scraping tools in the background and may hook into existing tools for
recommendations and visualisations.

A conversation with the owner on the same day went through every topic of the design ledger (on
the unmerged branch `claude/design-record`), one at a time. Of the owner's answers, these bear on
the shape, paraphrased and all of 2026-12-25:

- **The yardstick.** Code that stays concise and easy to extend, built on established design
  patterns, is among the most important goals. The presentation must respond at once, and be kept
  apart from the logic well enough that both can be extended easily.
- **Languages.** Constellate may use several languages, Python for certain tasks. In the owner's
  view Python does not hold up well once a project grows, and speed is not the only reason. They
  ruled out TypeScript for a backend, and chose Kotlin. Their other projects already bring more:
  game add-ons in Lua and a game rules parser in Haskell, and there will be many languages.
- **The shape.** It is too early for a detailed design, since no component has been developed; a
  shape close to microservices seemed reasonable to them. They described a core program with the
  topic services running inside it or separately, and a central hub program that controls several
  services or sub-programs.
- **Existing projects join.** The board game tracker (the sibling project of ADR-0002) is already
  evolving into one of these services, and the owner's game community site is to become part of
  Constellate as well; their data is Constellate's.
- **A program, not a website.** The owner asked why the central hub had become a website and not a
  program, since the front page could sit in a program as well. This reverses what three records
  say: `docs/00` makes v1 "a private website" and defers native apps, the website first; `docs/08`,
  Q-F, records the owner's view of 2026-12-23 that dressing the collection up as an app is of
  little use, and designs no app before the website is in use; `docs/07`, M2, repeats it. The split
  below, a core on the server and a separate client program on the PC and the phone, is this
  session's proposal. The nearest the owner came to confirming it is that they found the design
  page that drew it very good. The phone's Share button is no argument either way: Q-F records that
  a website installed on the phone receives a share too.
- **What faces the public.** Chosen parts handed to people who ask (2026-12-23); a calendar feed,
  which the calendar apps the owner named on 2026-10-06 subscribe to
  (`docs/ideas/concert-and-release-calendar.md`); and the owner's personal web page, to be hosted
  on the same server eventually.
- **Sign-in** was assumed by the sessions that built a website. There will be one sign-in for
  everything eventually; for now Constellate is built for the owner alone, and they do not want to
  think about login for a long time. [ADR-0004](0004-sign-in-stored-sessions.md), one owner
  password and stored sessions, is accepted and serves today's API.
- **The server.** It will be hosted on a remote Linux machine. Which one, and whether the stack
  fits on it, is still open: Q-E in `docs/08` says nothing is set up on either machine until it is
  answered.
- **How to proceed.** Start with small pieces that stand whatever changes in the less certain
  parts; the language mix outside the core becomes clearer as the parts are pinned down.

What stands from before: Postgres (the owner, 2026-12-23); nothing records what the owner plays
(2026-12-23); a backend other programs can use (Q-J, 2026-12-23); data structured per topic, with
no general framework holding a topic back (2026-12-23).

## Decision

Each point says whose it is: **the owner's**, with the date, or **proposed** by this session and
accepted by the owner with the text of #90.

1. **A core program with topic modules around it; a topic runs inside the core or as a service of
   its own** (the owner, 2026-12-25). This session reads the owner's central hub program as this
   core (proposed). A topic runs inside the core when it is small and in Kotlin; on its own when
   it is in another language, heavy or risky (a scraper, an AI agent), or an existing project; an
   existing tool is connected rather than rewritten (proposed).
2. **Kotlin for the core and for topics written in Kotlin** (the owner, 2026-12-25). Every other
   part takes its language when it is built (the owner, 2026-12-25). One language per deployable
   stays from ADR-0002: a language boundary is a process boundary, and nothing crosses it but a
   contract.
3. **Every part answers HTTP with JSON, described by an OpenAPI file it commits and CI checks**;
   clients are generated from it (proposed; the rule the owner accepted for the API with ADR-0002,
   extended to every part).
4. **Each service owns its data, on the one Postgres server; no part reads another's database**
   (Postgres: the owner, 2026-12-23; the split: proposed). A topic inside the core keeps its tables
   in the core's database, and no other topic reads them.
5. **Everything has a permanent address made of its id alone**, `constellate:<id>`, the id a
   UUIDv7 as `docs/02-domain-model.md` §8 already mints them. The core knows which part holds an
   id, so a thing that moves from one topic to another keeps its address (proposed).
6. **The core keeps the links between addresses, each with the owner's reason**; a link whose
   target is gone shows it as gone (proposed; the owner named links across many topics).
7. **One front door routes every request; each service runs in its own container, all started
   together on one machine** (proposed). Which machine is Q-E's; until it is answered, the
   development machine.
8. **Until sign-in exists, the front door refuses every route but health and the public ones**
   (proposed). For how their own devices reach the private parts meanwhile, the owner leans to a
   private network between those devices and the server (the owner, 2026-12-25), to be settled
   together with Q-E. ADR-0004 stays for the history-files service; the owner doubts it will hold,
   and fears it would slow the whole development down (2026-12-25).
9. **The public parts are what is handed over, the calendar feed and the personal web page** (the
   owner: hand-over 2026-12-23, the feed 2026-10-06, the web page 2026-12-25). The hand-over page
   and the feed are served only under an unguessable token that can be replaced, the mechanism the
   calendar idea and `docs/02` §5 already describe; each topic is let into the feed by name
   (proposed).
10. **Dates leave Constellate as one iCalendar feed** (the owner, 2026-10-06, who chose a feed the
    calendar apps subscribe to).
11. **Every service answers `GET <base>/health` with `{"status": "ok"}`**, as the history-files
    service does; the format for figures is chosen with the first service that has figures to
    report (proposed).
12. **Each interface of the core has the form its first caller needs** (proposed). A topic that
    moves out of the core gets the network form then; its calls to the core change with it. The
    build refuses an import from one topic into another, or into the core's insides, which keeps
    such a move possible; one list in the core names every topic.
13. **A client program on the PC and on Android is the main client**, from one Kotlin code base,
    Compose Multiplatform the leaning (proposed; see Context). `web/` stays as it is, today's
    client of the history-files service, and grows no further until the client program covers its
    screens (proposed).
14. **Broadcasts go through one broker**, the CloudEvents envelope the leaning (proposed, accepted
    with #90). The broker, and the choice of its product, come with the first topic that announces
    something to listeners it does not know (the owner, 2026-12-25: when a topic needs it). A
    broadcast must not be lost while a listener is down (proposed).

The languages, part by part:

| Part | Language | Whose |
|---|---|---|
| The core and the Kotlin topics | Kotlin, served by Ktor | the owner, 2026-12-25 |
| The client program | Kotlin | proposed, with point 13 |
| Workers, AI agents, analysis | chosen per worker, often Python | the owner, 2026-12-25 |
| The history files (today's `api/`) | Python, as it is | ADR-0002, kept |
| The tracker, the community site and its add-ons, the rules parser | their own | the owner, 2026-12-25 |

## Consequences

- **ADR-0002 is superseded.** Its Python package, the importers of the history files and the
  timeline built on them, becomes one service among the others, as it is. Its website stops being
  the main client (point 13). Its file-ownership map, drawn along SQL inside one Python package,
  covers that service only: `.claude/agents.local.md` gains a row per service as each arrives.
- **The standing constraints move with it.** "The API is the only path to data" holds per service.
  "`api/openapi.json` is committed and CI-checked" becomes every service's contract. "One ingestion
  path", "the log holds no catalogue data" and "no item is merged across services" stay, as rules of
  the history-files service. "One language per deployable" stays as it is. The root `CLAUDE.md`
  states them so.
- **Q-J's answer** (the website stays a project of its own, so other programs can use the backend)
  keeps its reason and loses its subject: every service has a contract. Q-F is answered in part by
  point 13. `docs/00` and `docs/03` follow; `docs/03` opens with the system once the skeleton
  stands.
- **The roadmap.** Its first rule stands: the collection comes before anything that reads it. The
  first slice is the skeleton, then addresses and links, then one worker in another language that
  talks to the core by a direct request (`docs/reviews/system-shape/shape.md`). The broker and the
  calendar feed come when a topic needs them (the owner, 2026-12-25); the feed with Events, which
  also waits on Q-G. M2, the collection, stays next after the slice: its
  first topic is Music, whose tables #74 proposes, to be rewritten as data of Music's own; Q-H and
  Q-I are answered within it (proposed).
- **What becomes easy.** A topic in any language, an existing project joining, a failing scraper
  that takes nothing else down.
- **What it costs.**
  - More programs to run and update, for one person.
  - Memory. Measured on the development machine on 2026-12-25: the core's skeleton, idle, 90 MiB;
    the front door 13 MiB. Another JVM service is estimated at 100 to 250 MB, not measured; small
    Kotlin topics run inside the core for that reason. Whether the stack fits the server is Q-E's.
  - Plumbing again in Kotlin: what the Python package has for sign-in, errors, logging, settings
    and paging took 1,420 lines and 1,220 of tests (counted in #88); the core rebuilds the parts it
    needs.
  - The fleet's implementers, `scripts/gates.py` and the layering check know Python and React,
    ADR-0002's first reason. Each new language brings its own gate area and checks, reviewed like
    product code.
  - Links and search across topics depend on the core.
- **Not decided here**: the list of open questions in `docs/reviews/system-shape/shape.md`.

## Alternatives considered

- **The backend of #88 and #89**: an index of topics, a summary per topic and a search, behind a
  website. Rejected by the owner, as above. What survives of them is listed in the shape.
- **One program, a module per topic, one language.** The simplest to run. Lost because the owner
  expects many languages and existing projects in their own, and because one failing scraper would
  disturb the rest.
- **A separate program per topic from the start.** The most freedom. Lost because it draws every
  border before any component is known, gives one person fifteen programs to run, and makes links
  and search across topics hard. Point 12 keeps it reachable.
- **A website as the main client.** What the record said until today (Context). It stays for what
  others see, as the hand-over page, and `web/` stays for today's screens.
- **A broker now**, ahead of any listener. Set aside by the owner, 2026-12-25: it comes when a
  topic needs it. A direct request already proves two languages working together.
- **Java instead of Kotlin.** As sound on the server, with missing values left to an added checker;
  weak for the client, since Android's current toolkit is Kotlin only.
- **Spring Boot instead of Ktor.** The most established framework, with the strongest tooling;
  heavier per service and driven by annotations. The owner chose Ktor (2026-12-25).
- **Flutter (Dart) for the client.** The most mature single code base for desktop and phone, and the
  best fit for a drawn desk; one more language that shares nothing with the core.
- **Python with a strict type checker for the core** (#88's cheapest path). Set aside on the owner's
  view of Python for a project of this size.
- **Go for the core.** Lean and simple to run; more lines per feature and fewer type features than
  the owner asks of the code.
