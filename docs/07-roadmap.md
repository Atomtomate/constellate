# 07 — Roadmap

> **Exploratory plan.** Ordering is the useful part; nothing here has an estimate yet.

*Last updated: 2026-12-23*

Ordered by dependency, not by date. Written on the day the repository was created and reordered the
same day, when the owner named the tracker as the first priority; the calendar was inserted as M3
on 2026-10-06, at the owner's direction. On 2026-12-23 the owner put the collection first and
turned recording down ([00](00-vision-and-scope.md)), so M1 ends with the import of the history
files. The GitHub milestones mirror the headings here, and `scripts/check_board.py` says when they
do not.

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

What the history files of Spotify and YouTube say was listened to and watched, in one store, for
the owner to choose from.

- **The scaffold**, first: `api/` and `web/` laid out along the overlay's ownership map, the
  layering check, and the gate areas with their workflows — no product endpoint and no table
  yet (ADR-0002) — **done** *(2026-10-11, PR #9)*.
- Spotify's extended streaming history, imported from its file. *(Built, PR #46, and corrected in
  #60, which is open; the owner's real file is expected around 2027-01-22, #15.)*
- YouTube's watch history, imported from Google Takeout's file. *(Built, PRs #51 and #58; the
  owner's first real file was imported into a trial copy in December 2026, #16.)*
- A timeline of both, and totals by day, week and month, and by artist, channel, track and
  video — **done** *(2026-12-16, PRs #43 and #47; seen with invented plays only)*.
- The whole log exported, in a plain format, at any time (00's success criterion): the copy kept
  for years, because a database backup holds cache rows and live plays past what the services'
  terms allow and is kept at most five days (`02-domain-model.md` §4). Added 2026-11-04, from the
  M1 plan's Lane 9, which builds it: the criterion is 00's own, so no owner decision was needed —
  **done** *(2026-12-16, PR #48)*.
- Private, single user; the owner signs in — **done** *(2026-12-16, PRs #41 and #44)*.

**Dropped on 2026-12-23:** every live source. The Last.fm scrobbles (#12), the Spotify poller (#13,
#14), YouTube's daily capture (#11), and the totals split that waited behind them (#29).

**Done when:** both files are imported, and a favourite of years ago can be found in them.

---

## M2 — The collection

**The product, and next.** What the owner chooses, with what they want to say about it.

What they want to add first, what they write down about an entry and how they add one is being
asked; the bullets below are what was planned before and change with the answers.

- Add a video, a song, a creator or a site: pick it from the imported history, or bring it in from
  outside, from the phone too. An entry needs no play: `02-domain-model.md` §5 has room for it.
- Describe it: a rating, a note, themes. Creator and link come with it.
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
Nothing here is designed until M2 is in use.

---

## Sequencing rules

1. **The collection before anything that reads it.** The calendar and the constellations are made
   of its entries.
2. **Ask before planning in full.** One question about the goal, then the plan. The companion app
   was planned the other way round.
3. **Sources are adapters.** Every source produces the same item; the first source decides nothing
   the second cannot use.
