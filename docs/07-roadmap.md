# 07 — Roadmap

> **Exploratory plan.** Ordering is the useful part; nothing here has an estimate yet.

*Last updated: 2026-12-16*

Ordered by dependency, not by date. Written on the day the repository was created and
reordered the same day, when the owner named the tracker as the first priority; the calendar
was inserted as M3 on 2026-10-06, at the owner's direction. The GitHub milestones mirror the
headings here, and `scripts/check_board.py` says when they do not.

---

## M0 — Foundations — **done** *(2026-10-05)*

The repository, the agent fleet and the written plan — no product code.

- Repository on GitHub, the agent fleet mounted as a submodule, the overlay, the hooks and
  the record scripts — **done** *(2026-09-23, the first commit)*.
- The name — **done** *(Constellate, confirmed by the owner 2026-09-23)*.
- The scope in [00](00-vision-and-scope.md) corrected by the owner — **done** *(2026-10-05,
  from the owner's answers on the capture paths; the M0 consolidation)*.
- The data sources researched (Q-D): how Spotify's and YouTube's history is obtained,
  backfilled and kept current, with what fields and what limits, as
  `01-data-sources-spotify.md` and `01-data-sources-youtube.md` — **done** *(2026-09-23,
  PRs #2 and #3)*.
- The domain model sketched — an event, an item, a creator, and the room the atlas needs
  later (Q-C) — as `02-domain-model.md` — **done** *(2026-09-23, PR #4, with ADR-0003, the
  ingestion seam)*.
- The stack decided (Q-B), as an ADR, and with it the file-ownership map in
  `.claude/agents.local.md` that the implementation agents need before any of them can run —
  **done** *(2026-09-23, PR #1, ADR-0002)*.

**Done when:** the questions above have answers written down, and an implementation agent
can be briefed against an ownership map.

---

## M1 — The tracker

The owner's first priority: what was listened to and watched, when, and for how long.

- **The scaffold**, first: `api/` and `web/` laid out along the overlay's ownership map, the
  layering check, and the gate areas with their workflows — no product endpoint and no table
  yet (ADR-0002) — **done** *(2026-10-11, PR #9)*.
- Spotify listening history into the store, each play with track, artist, album, start time
  and duration: the extended streaming-history export as the backfill and the record;
  Last.fm's scrobbles as the live tail, with no Spotify app; the Web API playback poller as an
  optional source on top, for measured listened time. The log never depends on the poller.
  *(2026-12-16: the export importer is built, PR #46, and proven on invented fixtures only; the
  owner's real export is pending, #15. Last.fm and the poller are not built, #12 and #13.)*
- YouTube watch history into the store, each watch with video, channel, start time and
  duration: Takeout as the backfill; the Data Portability API for daily capture, or scheduled
  Takeout if its spike fails; lengths from the Data API's `videos.list`, held as a cache.
  *(2026-12-16: the Takeout importer is built, PR #51, and proven on invented fixtures only; the
  owner's real Takeout is pending, #16. Daily capture waits on its spike, #11; lengths are not
  fetched yet.)*
- A timeline of both, and totals by day, week and month, and by artist, channel, track and
  video — **done** *(2026-12-16, PRs #43 and #47; seen with invented plays only)*.
- The whole log exported, in a plain format, at any time (00's success criterion): the copy kept
  for years, because a database backup holds cache rows and live plays past what the services'
  terms allow and is kept at most five days (`02-domain-model.md` §4). Added 2026-11-04, from the
  M1 plan's Lane 9, which builds it: the criterion is 00's own, so no owner decision was needed —
  **done** *(2026-12-16, PR #48)*.
- Private, single user; the owner signs in — **done** *(2026-12-16, PRs #41 and #44)*.

**Not in M1**, at the owner's word of 2026-11-03 (`02-domain-model.md` §8; issue #29): the YouTube
Music split and private-session filtering, which ship after it as columns promoted from `raw`.
M1's totals count private-session plays and do not split YouTube Music.

**Done when:** a week of real listening and watching is in the log with nothing typed, and
the totals match what the owner remembers.

---

## M2 — The collection

The atlas begins: the things the owner rates, on top of the log.

- Mark an item a favourite, rate it, note it, give it themes; the item is the same one the
  log already knows.
- Websites as a source: capture a site or a page with creator and themes.
- Browse and search by theme, creator, source, time and rating.

**Done when:** the owner's existing favourites are in, and a new one goes in from a phone in
under thirty seconds.

---

## M3 — The calendar

The first feature that reads the atlas forward: upcoming concerts of the owner's bands and the
release dates of the games and films they have bookmarked, as a calendar the phone subscribes
to. Its origin and its research are
[`ideas/concert-and-release-calendar.md`](ideas/concert-and-release-calendar.md); what it adds
to the model is Q-G.

- The calendar typed by hand: a table of occasions, and a page that lists them, where the
  owner types one and marks one *going* or *not interested*.
- An ICS feed of it, with reminders, subscribable from Proton Calendar and Google Calendar.
- Then the feeds, which fill it with nothing typed. Which feeds, and for which bands and
  releases, are the idea's open questions; its leaning is Ticketmaster Discovery for concerts,
  TMDB for films, and Steam and IGDB for games.

**Done when:** the next concert of one of the owner's bands appears on the owner's phone
without being typed.

---

## M4 — Constellations and recommendations

The two questions the atlas exists for.

- Constellations: a named group of items or creators with its reason written down; found
  by theme, by time, by member.
- Recommendation lists: named, ordered, built from the collection, shareable read-only by
  link.

**Done when:** the next "what do you recommend?" is answered with a link.

---

## M5 — The apps

What "a system of apps" means is Q-F; this milestone is a placeholder for its answer.
Nothing here is designed until M1 has proved the model.

---

## Sequencing rules

1. **The log before the atlas.** A favourite is a flag on an item the log knows; building
   the atlas first would build the item model twice.
2. **Sources are adapters.** Every source produces the same event and the same item; the
   first source decides nothing the second cannot use.
3. **Backfill before live capture.** The export the owner can request today holds years;
   the poller holds what happens from the day it runs. The first shows whether the model
   holds before the second is built.
4. **Ship M1 before starting M2.** A half-finished log plus a half-finished collection is
   how a project like this dies.
