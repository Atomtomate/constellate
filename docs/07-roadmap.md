# 07 — Roadmap

> **Exploratory plan.** Ordering is the useful part; nothing here has an estimate yet.

*Last updated: 2026-12-23*

Ordered by dependency, not by date. Written on the day the repository was created and reordered
the same day, when the owner named the tracker as the first priority; the calendar was inserted as
M3 on 2026-10-06, at the owner's direction. On 2026-12-23 the owner wanted what they choose
collected and nothing recorded ([00](00-vision-and-scope.md)); the same day they ended M1 as it is
built, and M2 is next after the system's skeleton (added 2026-12-25). The GitHub milestones mirror
the headings here.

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

What the history files of Spotify and YouTube say was listened to and watched, in one store.

- **The scaffold**, first: `api/` and `web/` laid out along the overlay's ownership map, the
  layering check, and the gate areas with their workflows — no product endpoint and no table
  yet (ADR-0002) — **done** *(2026-10-11, PR #9)*.
- Spotify's extended streaming history, imported from its file. *(Built, PR #46, and corrected in
  #60; the owner's real file is expected around 2027-01-22, #15.)*
- YouTube's watch history, imported from Google Takeout's file. *(Built, PRs #51 and #58; the
  owner's first real file was imported into a trial copy in December 2026, #16.)*
- A timeline of both, and totals by day, week and month, and by artist, channel, track and
  video — **done** *(2026-12-16, PRs #43 and #47; seen with invented plays only)*.
- The whole log exported, in a plain format, at any time (00's success criterion): the copy kept
  for years, because a database backup holds cache rows past what the services' terms allow
  (`02-domain-model.md` §4). Added 2026-11-04, from the M1 plan's Lane 9, which builds it: the
  criterion is 00's own, so no owner decision was needed — **done** *(2026-12-16, PR #48)*.
- Private, single user; the owner signs in — **done** *(2026-12-16, PRs #41 and #44)*.

**Set aside on 2026-12-23**, by the coordinator's reading of "nothing recorded": every live source.
The Last.fm scrobbles (#12), the Spotify poller (#13, #14) and YouTube's daily capture (#11). The
issues stay open and nobody works on them.

**After M1**, at the owner's word of 2026-11-03 (`02-domain-model.md` §8; issue #29): the YouTube
Music split and private-session filtering, as columns promoted from `raw`. Until then the totals
count private-session plays and do not split YouTube Music. Both belong to the patterns, which
come second to the collection, and are made where the files are read.

**Video lengths** are built (#57) and only the totals use them. They are not fetched for the owner's
real history before something runs once a day to delete the rows older than 30 days, as YouTube's
terms require (`02-domain-model.md` §4).

**Ended on 2026-12-23**, as it is built: the owner decided that their real history files stay out
of the log. What is built stays and rests. A list to choose from and the patterns can both be read
from the files directly (the reviewer's trials, branch `claude/review-trials`), and a later import
can delete an artist that Spotify renamed, with what the owner wrote about them, if the collection
hangs on the log's tables (Q-I). The Spotify file is still checked when it arrives, in a database
that is thrown away afterwards. Whether the log goes for good is asked once M2's first version is
in use.

---

## The first slice of the system — **done** *(2026-12-25, PR #92)*

The owner accepted [ADR-0006](adr/0006-a-core-with-topic-services.md) on 2026-12-25 and asked for
the skeleton first. The slice is [`reviews/system-shape/shape.md`](reviews/system-shape/shape.md)'s,
on the development machine until Q-E is answered: the skeleton now, the Kotlin core, the front
door, a container per service and health; the rest is decided with the first topic.

The broker and the calendar feed come when a topic needs them (the owner, 2026-12-25): the broker
with the first topic that announces something, the feed with Events. The first sequencing rule
below stands: the collection, M2, comes before anything that reads it.

*Since 2026-12-27* ([ADR-0007](adr/0007-separate-apps-over-a-broker.md)) the broker comes now, with
the app framework and the first scaffolding for observability beside it. Events was put first on
2026-12-26, in a repository of its own, and its first service is built. The app framework, and with
it the exchange, was started on 2026-12-27. When Music and M2 follow is not decided. M2 is part of
the knowledge base since the same day, and so is the list of ids that a link between two apps needs;
whether that list comes before the rest of it is open.

**Done when:** the front door answers the core's health and refuses every other route from
outside.

---

## M2 — The collection

**The product, next after the system's skeleton.** What the owner chooses, with what they want to
say about it. *Since 2026-12-25 its first screen is built in the client program, not on the
website (ADR-0006, point 13). Since 2026-12-27 the knowledge base holds it, an app of its own that
is also the collector ([the general design](design/general.md)).*

**Artists and channels first**, added with the phone's **Share button**, beginning with those the
owner already follows (the owner, 2026-12-23). The same day they decided that the collection is
stored on its own, apart from the log, and that the website stays a project of its own. How the data
inside is structured is still open (Q-I in [08](08-open-questions.md)) and comes before the first
table: what matters most is data that is kept in fields and kept up, and each type of media has
fields of its own.

- Add an artist or a channel: shared from the phone, or picked from a list made from the history
  files. Whether the services hand out a list of whom the owner follows is looked up before the
  plan. Then videos, songs and websites. Where title and creator of an entry nobody played come
  from is Q-H.
- Describe it, starting with a rating, a note and themes. The owner decided on 2026-12-23, on a
  sketch: each kind of entry has its own set of fields, which they add to and take from on the
  website; a single entry can have extra ones; a field taken away hides what was written in it,
  and putting it back shows it again.
- Browse and search by theme, creator, source, time and rating.
- It is not dressed up as an app (the owner, 2026-12-23). The coordinator read that as a quiet
  reference work, led by text, and the owner turned that sketch down the same day. They work the
  form out in a session of its own, step by step; what a deep entry holds, and whether links between
  entries come here from M4, is settled there. No screen of the collection is built before that.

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
Nothing here is designed until M2 is in use. *Since 2026-12-25 the client program on the PC and on
Android begins with M2's first screen ([ADR-0006](adr/0006-a-core-with-topic-services.md), point
13), and since 2026-12-27 it is a hub and an interface per app, the phone later (ADR-0007); what
else this milestone holds is asked once M2 is in use.*

---

## Sequencing rules

1. **The collection before anything that reads it.** The calendar, the constellations and the
   patterns come after its first version is in use. It replaces "The log before the atlas" and "Ship
   M1 before starting M2": the item model those protected is built.
2. **Sources are adapters.** Every source produces the same event and the same item; the first
   source decides nothing the second cannot use.
