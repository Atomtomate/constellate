# Constellate: the general design

Layer 1, 2026-12-27, at [change 1](changes.md#the-changes). It gives direction, not a specification.
It holds only what shapes everything else. Details live one layer down, as ideas, and stay open
until the part they belong to is designed. How it is kept: [README](README.md).

## The picture

```
 ┌ app ──────┐ ┌ app ──────┐ ┌ app ──────┐    ┌ hub ──────────┐
 │ interface │ │ interface │ │ (none)    │    │ shows docked  │
 │ service   │ │ service   │ │ service   │    │ interfaces    │
 │ own data  │ │ own data  │ │ own data  │    │ side by side  │
 └─────┬─────┘ └─────┬─────┘ └─────┬─────┘    └───────┬───────┘
       │ opt in      │             │                  │
 ══════╧═════════════╧══ the exchange (a broker) ═════╧════════
              messages, each with a written spec

   app framework: a default app structure, and the code
   every app repeats
   observability: sees Constellate as one app, healthy or not
```

## The owner's decisions (2026-12-26 and 2026-12-27)

| # | Decision |
|---|---|
| 1 | Constellate is a collection of projects kept deliberately separate, each in a repository of its own. Each must be able to run on its own |
| 2 | Apps may depend heavily on each other's data: the calendar uses data from contacts, and so on |
| 3 | They cooperate through a broker they opt into: NATS with JetStream from the start, so an app that reconnects replays what it missed |
| 4 | Contracts and message specifications are a first-class dimension |
| 5 | How an app's interface reaches its own data is the app's choice. An app may be one program with a headless start, or have no interface at all |
| 6 | New interfaces are Kotlin. Where service and interface are disentangled, an interface can be offered standalone, in the hub, and later on the phone. PC first |
| 7 | The existing board game tracker and community site are part of this and must fit, with their own frontends |
| 8 | The phone's Share button belongs to the collector, not to the hub |
| 9 | An app framework with a shared library inside: it provides a default app structure and the code every app repeats, the broker code first |
| 10 | Beyond that structure the framework imposes little. Storage may be described more closely, since every app has it; where an existing solution fits, it is chosen over an invented one. Apps may be built differently, and the framework is changed when a better idea comes |
| 11 | Observability scaffolding is built alongside. The observability application is a tool for all the owner's applications, in which Constellate is one entry |
| 12 | Every project has a `ROLE.md` that says what it holds and what it leaves to the others |
| 13 | The design changes while the apps are built. A change found in one app reaches the others by a [light, numbered process](changes.md) |
| 14 | The design is layered. This layer stays general; specifics belong to the part they concern; open questions stay open where they do not decide the broad shape |

**The app framework at a glance** (decisions 9 and 10)

| Provides | Leaves to the app |
|---|---|
| A default structure: four places (message, database, core logic, UI) | How its logic is written inside them |
| Three levels of separation for those places: modules, coroutines, threads | Which level it runs at |
| The code every app repeats, the broker code first | Whether to use the structure at all |

## The principles that follow

The design session's reading of those decisions, for the owner to confirm or correct.

| Principle | Means | Left to |
|---|---|---|
| Run alone, opt in to cooperate | An app works with nothing else running. What needs other apps appears when it connects | Each app |
| Cooperate over the exchange | No app reads another's store. Every message has a written spec and one owning app | [The exchange](exchange.md) |
| An app owns its data | One owner per kind of thing. How others get at it is the exchange's design | [The exchange](exchange.md) |
| Interface apart from service | An interface can run in its own window or docked in the hub. Packaging is the app's choice | [The hub](hub.md) |
| One framework for apps | It provides a ready structure as the default, not as a condition. The written specs are the contract, so an app in another language, or one built differently, still fits | [The app framework](app-framework.md) |
| One health answer | Each app can say how it is; Constellate rolls that up into one answer | [Observability](observability.md) |

## The layers

| Layer | Document | Holds | Binds |
|---|---|---|---|
| 1 | This page | The owner's decisions, and the principles read from them | The decisions |
| 2 | [The exchange](exchange.md), [the app framework](app-framework.md), [the hub](hub.md), [observability](observability.md), [the apps](apps.md) | Ideas, traps found in review, open questions, per part | Only rows marked as the owner's |
| 2 | Each project's own repository: its `ROLE.md` and its own decisions | What the project holds, offers, uses and must read | That project |
| 3 | Explored detail for [the exchange](explored/exchange.md), [the app framework](explored/app-framework.md) and [observability](explored/observability.md) | One worked-out variant per part | No |

An idea moves up to this page only when a part's design shows that every app must share it.

## Open on purpose

| Question | Explored in | Matters when |
|---|---|---|
| How messages are ordered and races are settled. Leaning (the owner, 2026-12-27): the standard log approach, every message stored with a sequence number | The exchange | The first two apps exchange changes |
| Which kinds of message there are | The exchange | The first message |
| What an address of a thing looks like across apps | The exchange | The first link between two apps |
| The format of a message spec, and how it is checked | The exchange | The first message |
| Whether a core remains, as one more app, and what it holds | The exchange; the hub | The first link between two apps |
| How an interface reaches its service from another machine, and how the owner's devices reach private parts | The hub | The first interface on another machine than its service |
| Where the app framework lives, now that each app has its own repository. The design session recommends a repository of its own | The app framework | The first shared code |
| What the framework guarantees at each level of separation | The app framework | The first app |
| Which project builds the observability application | Observability | Before its first screen |
| How the tracker and the community site join | The apps | Each joins |
| The knowledge base and the notes tool holding the same items | The apps | The collector is designed |

## Where this departs from ADR-0006

[ADR-0007](../adr/0007-separate-apps-over-a-broker.md#decision) says it point by point.
