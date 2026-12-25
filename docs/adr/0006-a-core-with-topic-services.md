# ADR-0006 — A core with topic services, and a language per part

- **Status:** Proposed
- **Date:** 2026-12-25
- **Would supersede:** [ADR-0002](0002-the-stack.md), on acceptance (Consequences)

## Context

Two plans for the front page were written on 2026-12-25, a stack plan (#88) and architecture plans
(#89). Both took the backend to be what serves one page: a list of topics, one summary per topic,
a search. The owner rejected that the same day, paraphrased: it turns Constellate into an ordinary
website built from a template, a static page of decades ago, which is far from what they intended
and had said at the start. The topics will play very different roles. Contacts and events are to
be their contacts book and calendar, and so must work with existing tools or take their place;
music and YouTube will have scraping tools in the background and may hook into existing tools for
recommendations and visualisations.

A conversation with the owner on the same day gathered every topic of the design ledger, one at a
time, and what each is for. The shape below is what came up across them. Of the owner's answers,
these bear on it, paraphrased and all of 2026-12-25 unless dated otherwise:

- **The yardstick.** Code that stays concise and easy to extend, built on established design
  patterns, is among the most important goals. The presentation must respond at once, and be kept
  apart from the logic well enough that both can be extended easily.
- **Languages.** Constellate may use several languages, Python for certain tasks. In the owner's
  view Python does not hold up well once a project grows, and speed is not the only reason. They
  ruled out TypeScript for a backend. Their other projects already bring more: game add-ons in Lua
  and a game rules parser in Haskell, and there will be many languages.
- **The shape.** It is too early for a detailed design, since no component has been developed; a
  shape close to microservices seemed reasonable to them. The owner settled on a central hub
  program that controls several services or sub-programs, and on Kotlin for it.
- **Existing projects join.** The board game tracker (the sibling project of ADR-0002) is already
  evolving into one of these specialised services, and the owner's game community site is to
  become part of Constellate as well; their data is Constellate's.
- **What faces the public.** Chosen parts handed to people who ask; a calendar feed, which the
  calendar apps the owner named in October subscribe to
  (`docs/ideas/concert-and-release-calendar.md`); and the owner's personal web page, to be hosted
  on the same server eventually.
- **Sign-in** was assumed by the sessions that built a website. There will be one sign-in for
  everything eventually; for now Constellate is built for the owner alone, and they do not want to
  think about login for a long time.
- **How to proceed.** Start with small pieces that stand whatever changes in the less certain
  parts; the language mix outside the core will become clearer as the parts are pinned down.

What stands from before: Postgres (2026-12-23); one rented Linux server (`docs/08`, Q-E); nothing
records what the owner plays (2026-12-23); a backend that other programs can use (Q-J, 2026-12-23);
data structured per topic, with no general framework holding a topic back (2026-12-23).

## Decision

**Constellate is a core program with topic modules around it. A topic talks to the rest only
through published, language-neutral contracts, so it can run inside the core or as a service of its
own. The core, the topics written in Kotlin and the hub program are Kotlin; every other part takes
its language when it is built.**

In full, the parts that stand whatever the open questions become:

1. **Every part answers HTTP with JSON, described by an OpenAPI file it commits and CI checks.**
   Clients are generated from that file, in whatever language the caller is written in.
2. **Broadcasts go through one event broker, in the CloudEvents envelope.** A part announces what
   happened ("an artist was added", "a release was found") without knowing who listens.
3. **Each service owns its database on the one Postgres server.** No service reads another's.
4. **Everything has a permanent address**, such as `constellate:music/artist/<id>`, so that links,
   search, suggestions, the calendar and what is handed over can point at it across topics.
5. **The core keeps the links between addresses, each with the owner's reason.**
6. **One front door routes every request; each service runs in its own container**, all started
   together on the Linux server.
7. **Every service reports its health and its figures in one format**, which the Software projects
   topic shows. Which format is settled with the first service; OpenTelemetry is the leaning.
8. **Dates leave Constellate as one iCalendar feed.**
9. **The core and the Kotlin topics are modules of one build that refuses an import from one topic
   into another, or into the core's insides.** One list in the core names every topic. A topic
   runs inside the core when it is small and in Kotlin; on its own when it is in another language,
   heavy or risky (a scraper, an AI agent), or an existing project; and an existing tool is
   connected rather than rewritten.
10. **Only the hand-over page, the calendar feed and the personal web page face the public.** The
    front door keeps everything else private until sign-in is designed.
11. **The main client is a hub program on the PC and on Android**, from one Kotlin code base;
    Compose Multiplatform is the leaning. Constellate has no website of its own beyond the
    hand-over page.

One language per deployable stays, from ADR-0002: a language boundary is a process boundary, and
nothing crosses it but a contract.

## Consequences

- **ADR-0002 is superseded on acceptance.** Its Python package, the importers of the history files
  and the timeline built on them, becomes one service among the others, as it is. Its website and
  its file-ownership map, drawn along SQL inside one Python package, no longer describe the system:
  `.claude/agents.local.md` needs a map per service, which the first slice draws.
- **The standing constraints move with it.** "The API is the only path to data" holds per service.
  "`api/openapi.json` is committed and CI-checked" becomes every service's contract. "One ingestion
  path", "the log holds no catalogue data" and "no item is merged across services" stay, as rules of
  the history-files service. "One language per deployable" stays as it is. The root `CLAUDE.md`
  changes them when this is accepted; until then they stand.
- **Q-J's answer** (the website stays a project of its own, so other programs can use the backend)
  keeps its reason and loses its subject: every service has a contract, and the hub program is the
  main client. `docs/08` records that, and Q-F (what "a system of apps" is) is answered in part.
- **`docs/00`** says "a system of apps and a website"; it becomes a hub program, a hand-over page
  and a calendar feed, with topics as the frame. **`docs/03`** is rewritten around the core, the
  topic contract, requests and broadcasts; today's layering stays as the pattern inside each
  service. **`docs/07`**'s next step becomes the first slice below.
- **What becomes easy.** A topic in any language, an existing project joining, a failing scraper
  that takes nothing else down, a topic moving out of the core without its code changing.
- **What it costs.** More programs to run and update for one person; a broker to operate; a
  contract per part to maintain; roughly 100 to 250 MB of memory per JVM service, which is why
  small Kotlin topics run inside the core; and links and search across topics depend on the core.
- **The first slice**, each piece a pull request of its own: the skeleton (core, front door,
  containers, health), then addresses and links in the core, then the broker and its envelope with
  one worker in another language, then the calendar feed.
- **Not decided here**: which topics run inside the core; any topic's data; the hub program's
  toolkit beyond the leaning (Flutter is the strong second); the broker product (NATS is the
  leaning); the language of any worker; sign-in; suggestions, search across topics and the
  scheduler, which probably stand and are built later; whether the personal web page is fed by
  Constellate or hosted beside it.

## Alternatives considered

- **The backend of #88 and #89**: an index of topics, a summary per topic and a search, behind a
  website. Rejected by the owner, as above. What survives of them is listed in
  `docs/reviews/system-shape/shape.md`.
- **One program, a module per topic, one language.** The simplest to run. Lost because the owner
  expects many languages and existing projects in their own, and because one failing scraper would
  disturb the rest.
- **A separate program per topic from the start.** The most freedom. Lost because it draws every
  border before any component is known, gives one person fifteen programs to run, and makes links
  and search across topics hard. The decision keeps it reachable: any topic can move out.
- **A website as the main client.** It came with ADR-0002 from the sibling project and was never
  weighed against a program. A program is smoother, can use the whole screen and receives the
  phone's Share button directly; a website stays for what others see, as the hand-over page.
- **Java instead of Kotlin.** As sound on the server, with missing values left to an added checker;
  weak for the hub, since Android's current toolkit is Kotlin only.
- **Flutter (Dart) for the hub.** The most mature single code base for desktop and phone, and the
  best fit for a drawn desk; one more language that shares nothing with the core. The strong second.
- **C# with Avalonia.** One language everywhere and a strong desktop, with younger Android support.
- **Python with a strict type checker for the core** (#88's cheapest path). Closes much of the gap;
  set aside on the owner's view of Python for a project of this size.
- **Go for the core.** Lean and simple to run; more lines per feature and fewer type features than
  the owner asks of the code.
