# ADR-0007 — Separate apps that cooperate over a broker

- **Status:** Accepted
- **Date:** 2026-12-27
- **Accepted:** 2026-12-27, by the owner, with the point on Postgres changed the same day
  (Consequences, "Revised before the acceptance")
- **Revised:** 2026-12-27, after the acceptance, on points 5 and 13 (Consequences, "Revised on
  points 5 and 13")
- **Supersedes:** [ADR-0006](0006-a-core-with-topic-services.md); the table under Decision says
  which of its points still hold

## Context

ADR-0006 drew one system: a core program with its topics inside it or beside it, one client
program for all of them, and every part reached over HTTP. Two days of design with the owner
(2026-12-26 and 2026-12-27) and the first project repositories showed where that does not fit what
they want. Paraphrased:

- **Separate projects.** Constellate is a collection of projects they keep separate on purpose.
  One program for everything would mean that the calendar or the board game tracker could never be
  run alone; they would want that only if Constellate were one coherent idea. Events, Music and
  Contacts have repositories of their own since 2026-12-26.
- **That still need each other.** The calendar will use what the contacts know, and so on. They
  proposed a message broker, or another way of exchanging messages, that an app can opt into.
- **With replay from the start.** They changed their mind on the broker twice: "Later, when a topic
  needs them" on 2026-12-25 (ADR-0006), the plain broker now on 2026-12-26, and its stored streams
  at once on 2026-12-27, so that an app which reconnects gets what it missed.
- **No fixed inside.** How an interface reaches its own data depends on the app. An app may be one
  program that can start without its interface, or have none.
- **A shared structure, not a cage.** An app framework gives apps a common structure and the code
  they would all repeat, and imposes little beyond that.
- **Not watertight.** The general design stays general, since the apps are still to be explored.

## Decision

**Constellate is a set of separate apps. Each owns its data and can run alone, and those that opt
in cooperate over one message broker, NATS with JetStream.** What all of them share is written in
[`docs/design/`](../design/README.md), whose [general design](../design/general.md) holds the
owner's decisions; how it changes while the apps are built is
[`changes.md`](../design/changes.md)'s.

What that does to ADR-0006:

| Point of ADR-0006 | Now |
|---|---|
| 1. A core with topic modules around it | Replaced: a topic is an app that can run alone. Whether a core remains, as one more app, is open |
| 2. Kotlin for the core and the Kotlin topics; other parts choose | Stays. New interfaces of the apps are Kotlin too (the owner, 2026-12-26) |
| 3. Every part answers HTTP against an OpenAPI file; `docs/03`'s layering inside every service | Replaced: no part has to answer HTTP, and an app's inside is its own. The parts that answer HTTP today keep their committed, checked files; the layering stays the history-files service's; `docs/03`'s conventions stay where a project names them, as Events and Music do |
| 4. Each service owns its data, on the one Postgres server; no part reads another's database | The rule stays; the one server goes. On the owner's server, each app that uses Postgres runs one of its own, so that it can be started, updated and restored alone (the owner agreed on 2026-12-27). It costs about 35 MB of memory per app, as the events session reported on 2026-12-27. That a development machine may go on sharing one is the design session's reading. Tables of a topic inside the core no longer arise |
| 5. An address made of the id alone; the core knows which part holds it | The id alone stays. It comes from the knowledge base, and nobody keeps which app holds the thing: a question about an id goes to all connected apps (the owner, 2026-12-27) |
| 6. The core keeps the links | Open, with the core |
| 7. One front door; a container per service, all started together | The front door and the containers stay for what is reached over HTTP on the server. "All started together" goes: each project starts its own. That the broker is not reached through it is the design session's reading |
| 8, 9, 10. Sign-in, the public parts, the calendar feed | Stay. Events serves the calendar feed, not the core (the owner agreed on 2026-12-27) |
| 11. `GET <base>/health` on every service | Stays for parts that answer HTTP. How an app without HTTP says how it is: the observability page |
| 12. No import from one topic into another; one list of topics | The first half stays, wherever two apps share a build. The list goes with the core |
| 13. One client program, on the PC and on Android, whose first screen is the collection's | Changed: a hub on the PC, and an interface per app that can also run by itself. It stays a program in Kotlin and not a website; the phone comes later. The knowledge base holds the collection, and with it M2's first screen (the owner, 2026-12-27). `web/` stays as it is and grows no further |
| 14. One broker, later, when a topic needs it; no broadcast lost while a listener is down; the CloudEvents envelope as the leaning | One broker stays and now carries all cooperation, not broadcasts alone. It comes now: NATS. That nothing is lost while a listener is down stays, by JetStream's replay. The envelope is open, with the form of a message |

## Consequences

- **Revised on points 5 and 13.** *2026-12-27, change 3.* The accepted text left open what an
  address looks like and which app holds the collection. The owner then decided where ids come
  from, how a thing is found, and that the knowledge base holds the collection. Safe to change: no
  app points to another's thing yet, and nothing of the collection is built.
- **Revised before the acceptance.** *2026-12-27.* The text merged in #93 kept ADR-0006's one
  Postgres server for the apps on the owner's server. The events project pointed out that it ties
  the apps' upgrades and restores together, which running alone is meant to avoid. Safe to change:
  the first setup on that server, Events', was already planned this way.
- **The projects set up against ADR-0006 have to follow.** Events, Music and Contacts name its HTTP
  rule as binding. This is change 1 in [`changes.md`](../design/changes.md#the-changes), and the
  first use of that process. What Events has built over HTTP stays valid as its own interface.
- **The shape** ([`shape.md`](../reviews/system-shape/shape.md)) describes the system before this
  decision. Its picture, its list of what the core offers and its rules for the pieces to come no
  longer lead; its topics and its open questions are still read.
- **What becomes easy.** Trying one app without the others; an existing project joining as it is;
  an app that was away catching up.
- **What it costs.** A broker to run. A written spec for every message, without the generated
  clients OpenAPI gives. Several repositories, and a process that keeps them on one design. More
  programs for one person, which ADR-0006 already feared.
- **Not decided here:** the general design's
  [open list](../design/general.md#open-on-purpose).

## Alternatives considered

- **One client program with a module per topic**, on a shared kernel. Proposed by the design
  session and turned down by the owner on 2026-12-26: no app could run alone.
- **Apps that never ask each other**, with a core that reads each one's changes. Turned down the
  same day: apps depend on each other's data.
- **HTTP between the projects, with a numbered change list in each and a broker later.** The events
  project proposed it on 2026-12-26, before this decision. Simplest to run, and its change list is
  kept as the first idea to try behind the broker. Lost because each reader has to know and ask
  every project, and the owner wants replay from the start.
- **gRPC.** Strong for typed requests; it is no exchange, so events would still need a broker.
- **Kafka.** The most capable log; heavy to run for one person. The events session measured about
  190 to 315 MB idle, against about 5 MB for NATS (2026-12-26).
- **A fully specified exchange and storage** (revisions, restore counters, an outbox). Worked out
  and reviewed, then set aside by the owner on 2026-12-27 as too specific for now. It is kept in
  [`explored/`](../design/explored/exchange.md).
