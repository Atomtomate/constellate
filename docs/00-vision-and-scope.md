# 00 — Vision & Scope

> **Exploratory plan.** Everything here is a sketch to argue with, not a specification.
> Settled choices live in [ADRs](adr/); everything else is provisional. It was written on the
> day the repository was created, from two short messages of brief, and the owner's answers
> since are dated where they stand.

*Last updated: 2026-12-23*

## The brief, in the owner's words

> I want to build a system of apps and a website that tracks my favorite YouTube videos,
> music and websites. I routinely get asked for recommendations or look for past groups of
> creators or artists that are thematically linked. This is the very broad scope.

And, the same day, the first priority:

> First things: I need tracker for spotify, youtube. what I watch/listen to how long and
> when.

**Three months later the owner turned the priority around** *(2026-12-23)*. They decided:

- Constellate gathers what they choose themselves, with their own reviews, thoughts and details. It
  does not record what they do.
- The history files Spotify and YouTube hand out stay, to choose from.
- Patterns in the full history are wanted too, and come second to the collection.
- Artists and channels are collected first, and added with the phone's Share button.
- It goes deep, and has one user, for whom it need not look like an app. Chosen parts of it can be
  handed to somebody who asks for recommendations.
- What matters most is data that is kept in fields and kept up. Free text has a place, and is not
  how an entry is normally made.
- Each type of media has fields, displays and small helper programs of its own. No core common to
  all types is seen yet.
- The website and the backend stay two programs that know little of each other, so that other
  programs can use the backend too.

Their words are kept outside this repository. Everything else in this document that is dated
2026-12-23 is the coordinator's reading of these eight.

## Long-term vision (the thing we are steering toward)

One collection, and what helps to fill it:

1. **The collection.** The things the owner picks — videos, music, creators, websites — each
   with what they want to say about it, and the **links between them**: a theme, a scene, an era,
   a "these three all did that thing around then".
   It exists to answer two questions fast:
   - **"What would you recommend?"** — for a person, a mood or a topic: a list that can be
     handed over, not retyped from memory.
   - **"Who were those creators again?"** — the group of channels, artists or sites that
     were thematically linked, found by the theme or the time rather than by a name.

2. **The history files.** What Spotify and YouTube say the owner played, read from the files
   they hand out on request, so that a favourite of years ago can be found and picked instead of
   remembered. Nothing in them is part of the collection until the owner picks it. Later, patterns
   in them.

Reachable from a website and from whatever "a system of apps" turns out to mean (Q-F in
[08](08-open-questions.md)). *Since 2026-12-25* ([ADR-0006](adr/0006-a-core-with-topic-services.md),
accepted by the owner): each topic as deep as it needs, dates leaving as one calendar feed, and
programs in place of the website this document names. *Since 2026-12-27*
([ADR-0007](adr/0007-separate-apps-over-a-broker.md)): each topic is an app of its own that can run
alone, and they cooperate over a broker.

## What "v1" means

**The entries of the collection and their themes**: a private website where the owner adds an
artist or a channel they chose, from the phone's Share button, writes down what they want to
remember about it, and finds it again. Videos, songs and websites follow. The links between
entries are M4's. What can be written down about an entry is in [07](07-roadmap.md)'s M2.

## In scope for the first release

- One user: the owner. No accounts beyond that.
- Adding, describing, finding and changing an entry of the collection.
- Picking entries from a list made from the history files of Spotify and YouTube. How each file
  works is in [`01-data-sources-spotify.md`](01-data-sources-spotify.md) and
  [`01-data-sources-youtube.md`](01-data-sources-youtube.md).
- Everything exported, in a plain format, at any time.

The timeline and the totals built before the decision stay as they are, and nothing is added to them
before the collection is in use.

## Explicitly out of scope for the first release (proposed)

Listed so they can be cut without debate later, and so nobody quietly builds them:

| Deferred | Why it is safe to defer |
|----------|-------------------------|
| Constellations and recommendation lists | M4: they are made of entries, so the entries come first. |
| A calendar of concerts and releases | Its own milestone, M3, after the collection, whose favourites and bookmarks it reads *(the owner, 2026-10-06)*. |
| Recording what is played, by any means: a poller, Last.fm, a daily export, an app, an extension | The owner wants nothing recorded *(2026-12-23)*; that this means each of these is the coordinator's reading. Nothing of it is built or planned. The plan for an app is kept in [`ideas/companion-app.md`](ideas/companion-app.md). |
| Browsing history | Nothing is recorded. A website the owner picks is an entry like any other. |
| Playback of anything | The item links out; the source plays it. |
| Automatic recommendations | The owner is the recommender; the tool remembers. A model can be laid over a well-tagged log later and constrains nothing now. |
| Multiple users, social features, a public site | Nothing in a private single-user log prevents them later; an owner column from day one is the first cost and a uniqueness migration the rest (02 section 8), and the owner chose to pay the first now *(2026-11-03; [08](08-open-questions.md))*. |
| Native mobile apps | The website first; what the apps are is Q-F. *Replaced on 2026-12-25 by ADR-0006, point 13.* |
| Scraping a service's private pages | Imports use each service's export or API, or a file the owner already has. Public pages may be scraped for the calendar's feeds: politely, without a login, and only once each site's terms are read and recorded *(the owner, 2026-10-06)*. |

## Non-goals, permanently

- Not a media player, and not a download tool.
- Not a public database or a competitor to any existing service.
- Not a social network: sharing, when it comes, is a read-only list handed to a person.

## Success criteria for v1 (proposed)

- Something the owner comes across is in the collection within thirty seconds, from the phone, with
  what they want to say about it.
- "Who were those creators again?" is answered by the site for a theme, in one screen.
- An old favourite can be found in the history files' list and picked, without remembering its name.
- Everything can be exported, in a plain format, at any time.
