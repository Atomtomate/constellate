# 02 — Domain model

> **The model M1 builds on.** This is Q-C's answer, which [08](08-open-questions.md) records. It
> was written on three documents then on open pull requests, all merged since —
> `01-data-sources-spotify.md`, `01-data-sources-youtube.md` and the stack ADR
> (`0002-the-stack.md`) — and cites their findings by document, section and source number, so a
> claim can be traced to the page that made it. The owner's decisions of 2026-09-23 in it are the
> ingestion seam, as [ADR-0003](adr/0003-the-ingestion-seam.md), no merging of items across
> services, and Spotify's paths (§4). Those of 2026-10-19 and 2026-11-03 are the event with no item
> (§1), the key type, the owner column and the import choices (§8). What stays open is the rest of
> §8.
>
> **Since 2026-12-23 only the two history files feed it** ([08](08-open-questions.md), Q-D). What it
> says of live sources — Last.fm, the poller, the daily capture — describes nothing that is planned.
> §5 is what comes next.

*Last updated: 2026-12-23*

## The model in brief

A play or a watch is an **event**. Every source that saw it contributes an **observation** of it,
kept as the source sent it, and the event's item, start and duration are resolved from them by
precedence: the export's measured milliseconds beat the poller's estimate, whichever arrived
first. An event references an **item** — a track, an episode, a video — which each source knows
by an **item ref**: a URI, a video id. An item is by one or more **creators**. What a catalogue
API says about an item — its length, its category, its ISRC — is a **cache** with a fetch date,
never a column of the log, so YouTube's 30-day rule is honoured by deleting rows no event
depends on. Spotify's rule against keeping its API data indefinitely is honoured the same way,
and by keeping the Web API's plays only until the owner's own export replaces them.

Q-C's four open points, answered:

- **Does an event reference an item or carry a copy of its fields?** It references the item. The
  copy as the source named it at the time — the title Takeout recorded that evening — is in the
  observation's raw record, so nothing is lost by not copying it onto the event.
- **Is a creator an item in its own right?** No. Nothing plays a creator, and an "item" that
  meant two things would put a kind test in every total. The atlas points at either (§5).
- **Are a theme and a constellation one thing at two sizes?** The same shape, not the same
  meaning (§5).
- **How is an item that exists on two sources one item?** Within one service, by an identifier
  the service gives; across services, it is not (§3).

## 1. The nouns and their fields

What each noun is for and what its fields mean is here; the schema itself is
`api/src/constellate/models/` (§7).

### What is a column, and what is JSON

A **column** is what a total, a filter, a join or a constraint reads, and it means the same for
every source. Everything else a source says is kept as the record it sent — `raw`, verbatim JSON on
the observation, less the one field §8 strips. Two reasons. A parser fix is then a re-derivation
from stored records, not a new export request, and Spotify's takes up to a month
(`01-data-sources-spotify.md` §1, S3). And promoting a field later is cheap: add a column, fill it
from `raw` — a migration of one table, no re-import. The fields the owner's import choices promote
after M1 are YouTube's `header` (YouTube Music or YouTube, totalled apart) and Spotify's
`incognito_mode` (§8).

What stays in `raw` only: Spotify's `reason_start`, `reason_end`, `shuffle`, `skipped`,
`offline`, `incognito_mode`, `platform`, `conn_country`, the API's `context` (the playlist or
album a play came from); Takeout's `header`, `subtitles`, `activityControls`; the extension's
playback rate. Not even `raw` keeps the export's `ip_addr`, which is stripped on import (§8).

### Event

One play or one watch. The row every total and the timeline read.

| Field | Kind | Holds |
|-------|------|-------|
| `item_id` | column | The item played. Null only when no observation names one (below). |
| `service` | column | The service it was played on. Set at creation, never re-resolved (below). |
| `owner_id` | column | The one owner (§8). Set at creation, never re-resolved. |
| `started_at` | column | UTC, from the observation that saw the start most directly. |
| `duration_ms` | column | Time actually played. Set only when an observation measured it. |
| `duration_basis` | column | What the observations say about the duration: see below. |

**The duration's provenance.** The brief's three kinds — measured, the item's length, unknown —
are what a *total* reports. The event stores what its *observations* said instead, because
whether an item's length is known changes as the cache fills and empties, and the log must not
change with it (§4). The item's length also splits in two, because the sources give two
different reasons to use it:

| Basis | The observations say | A total reads |
|-------|----------------------|---------------|
| `measured` | how long it played | `duration_ms` |
| `to_end` | it played to its end | the cached length, as an estimate |
| `start_only` | only that it started | the cached length, as an upper bound |

Which source gives which basis is the source table's "Gives" column (below).
`to_end` rests on a report, not on Spotify's word. Last.fm's Spotify connection reads Spotify's
`recently-played` (S29), which reportedly lists only plays that reached, or nearly reached, their
end (`01-data-sources-spotify.md` §2, S24). With no cached length, a `to_end` or `start_only`
event reads as unknown. So a total is three
numbers and a count: measured time, estimated time, upper-bounded time, and events with no
number. The YouTube document's estimate `min(length, time until the next watch)`
(`01-data-sources-youtube.md` §5) is one way to read `start_only` events. It is computed when
read, because a backfill can insert an event between two others.

**The event carries no source, but it does carry a service.** An event may have three observations
from three sources; which one is "its" source has no single answer, so the observations carry
theirs. Its service has one answer: matching never crosses services (§2, §3), so every observation
on an event is of one service, and its item, when it has one, is of that service too. `service`
is therefore set when the event is created, from the draft's source, and never re-resolved, and a
total per service reads it, since an event with no item could not read it through the item.

**An event with no item.** A removed or private video appears in Takeout titled by its own URL, with
no channel, or with a generic title and no URL (`01-data-sources-youtube.md` §2). The watch
happened, at a known time, so it is an event, with a null item, unless there is a URL and the log
already has the video it names: then it is that item (§3). A watch stored before the log knows the
video keeps no ref and is not repaired later; its `record_key` holds the id. The URL is not taken as
a title, because a YouTube item keeps its first one. The timeline shows an event with no item,
per-item totals cannot, and a total says how many it left out. A play the Spotify export names by a
URI but no title is such an event too, unless the log already has the item, because an item's title
is the owner's own record's; it stays one, since a later file that has the title repeats its
`record_key`. The owner, 2026-10-19, asked "An unidentifiable watch
(a removed or private video) becomes an event with no item, which needs an immutable event.service
column that docs/02 §1 and §6 and ADR-0003 as written forbid; or a placeholder item per such record
instead. This gates the first migration too (issue #21).", chose "Null item, record rewritten first
(Recommended)": "Honest about what is unknown; the record edits (docs/02 §1 and §6, ADR-0003's
columns, the overlay's invariant) become Lane 1's precondition, done in the record step."

### Observation

One source's record of one event: the draft an adapter produced (§2), stored. Immutable once
written, and deleted only with its ingest run or where its source's terms require it (§4). It is
the ground truth the event's resolved columns come from, so changing a precedence or the way a
start is derived is a recompute over stored observations.

Fields: its event; its source and ingest run; `owner_id`, the one owner (§8), set at creation and
never re-resolved; `record_key`, unique, the upstream record's identity (§2); the item ref the
source named, if any; the source's own `started_at`, `ended_at` where the source saw the end
(§2's observed end, which pairing across streams compares; none for a scrobble, a watch or a
play made offline),
`duration_ms` and `duration_basis`; and `raw`.

### Item

A track, a podcast episode, an audiobook chapter, a video; later a web page. Fields: `service`,
`kind`, `title`, and `detail`, a JSON column of labels no total reads (an album name, a show
name).

The **title** comes from the owner's own records: the export's track name, or Takeout's title with
its verb stripped, "Watched" or the German "angesehen" (`01-data-sources-youtube.md` §2). It never
comes from a catalogue lookup, because a catalogue's data expires (§4). The one stand-in: a Spotify
track the Web API or Last.fm reported before any export named it carries that title until the
export's replaces it.

The **length** is not a field of the item. It is a cached fact with a fetch date (§4).

**Album.** Q-C lists the album among the items. M1 needs it only as a label on a track, and the
export gives only its name, with no identifier (`01-data-sources-spotify.md` §1), so it goes in
`detail`. When the atlas wants to favourite an album, the album becomes an item kind with a
track-to-album link. That adds a table and leaves the event table alone.

### Item ref

An identity by which a source names an item: a namespace and a value, unique together.
Namespaces to start with: `spotify:track`, `spotify:episode`, `spotify:chapter`, `youtube:video`,
and `lastfm:track` if Last.fm is a source (§3).
An item has one ref or more. Merging two items re-points one's refs to the other (§3).

### Creator

An artist, a channel, a podcast's show; later an author or a site. Fields: `service`, `kind`,
`name`. Its **creator refs** work like item refs: `youtube:channel`, and `spotify:artist-name`,
the identity of last resort (§3), with `spotify:show-name` for a podcast's show and for an
audiobook. Spotify's artist URIs come only from the Web API, so they are
catalogue facts in the cache (§4), not refs. An **item–creator** link holds the
role (artist, album artist, channel, show) and the position, because a track has several artists
and their order is part of the credit.

A YouTube video's channel id and name come from the owner's Takeout record, the tail of
`subtitles[0].url` (`01-data-sources-youtube.md` §2), so channels need no API.

### Source

One row per path into the store. The owner chose Spotify's paths on 2026-09-23 (§4):

- the export is the record;
- Last.fm's scrobbles are the live tail, and the backbone that must work with no Spotify app;
- the Web API's playback poller is optional, on top, for measured listening time.

The tracker reads no `recently-played` of its own, because Last.fm's connection already reads it
(S29). The poller's app also makes the catalogue lookups an ISRC comparison needs (§3).

| Source | Service | Gives | Cursor |
|--------|---------|-------|--------|
| `spotify-export` | Spotify | observations, `measured` | none: files |
| `lastfm-scrobbles` | Spotify | observations, `to_end`, names but no URI | newest scrobble time |
| `spotify-poller` | Spotify | observations, `measured` ± Δ; catalogue facts | the open play |
| `youtube-takeout` | YouTube | observations, `start_only` | none: files |
| `google-portability` | YouTube | observations, `start_only` | end of the last export window |
| `youtube-extension` | YouTube | observations, `measured` | none: it pushes |
| `youtube-data-api` | YouTube | catalogue facts only | none |

The cursor is JSON because its shape differs per source and only that source's adapter reads it.
A source row also carries `owner_id`, the one owner (§8), set at creation and never re-resolved;
its key stays unique across owners, and §8 says what that costs a second one.

### Ingest run

One row per run of an adapter: a file import, a poll, an extension batch. It records when the run
started and finished, how it ended, the file's hash for an import, what it counted (new, duplicate,
repeated, matched, rejected), and `owner_id`, the one owner (§8), set at creation and never
re-resolved. How it ended is one of three: `ok` means every batch committed and no record was
rejected; a run that rejected a record (§2) is `partial`, committed but not ok, so the hash check
reads the same file again once the parser is fixed; a run that rolled back is `failed`
*(2026-11-04, from Lane 2a's review; before this the rejected case fell to `failed` by
elimination)*. Three things come from it: the last successful poll per source, which the stack ADR
requires to be stored and shown and which counts only `ok` runs; an import that went wrong is
undone by deleting its observations and re-resolving their events; and a file offered twice is
recognised by its hash before it is parsed, unless the run that read it was not `ok`. An import
whose every file was recognised leaves one run, `ok` with nothing new and without a hash, which
stays with the run that imported the file. A file that could not be read at all leaves a `failed`
run that names it, also without a hash, so a good copy of it is new.

## 2. The ingestion seam

The decision this section details — one event per play, resolved by precedence from immutable
observations — is [ADR-0003](adr/0003-the-ingestion-seam.md), accepted by the owner on
2026-09-23. Its rules live there: the precedence, how matches pair, the cursor's transaction and
when an observation may be deleted. What follows is their detail, not a second statement.

### The draft event

Every adapter of a log source produces the same draft; a catalogue-only source yields facts for
the cache instead (`03-architecture.md`, "One ingestion path"). The adapter knows HTTP or a file
format and never SQL (the stack ADR's appendix). The draft carries everything the ingestion
service needs, so the service never has to go back to the source.

| Field | Holds |
|-------|-------|
| `source` | Which adapter produced it. |
| `record_key` | The upstream record's identity, in that record's namespace (below). |
| `item_ref` | Namespace and value, or none when the record names no item. |
| `item_hint` | Kind, title, album, creator refs and names, as the record gives them; none when it gives no title. |
| `started_at` | UTC. Observed, or derived: the export's is `ts − ms_played`, but for a play made offline (below). |
| `ended_at` | UTC. The instant the source saw the play end, when it saw one: the export's `ts`, the poller's closing sample, or the start of the item that came next; none for a scrobble, a watch or a play made offline. A pause sits between `started_at + duration_ms` and this, so pairing across streams compares observed ends, never derived ones *(2026-11-04, from Lane 2a's review)*. |
| `duration_ms` | The time measured, or none. |
| `duration_basis` | `measured`, `to_end` or `start_only`. |
| `raw` | The record as sent, less the catalogue facts below and the export's `ip_addr` (§8). |
| `catalogue` | Length, ISRC, per-track artists, when the response carried them. |

**A record the adapter cannot turn into a draft** — a field the source promised and did not
send, text the store cannot hold — is not silently dropped and does not stop the batch: the
adapter counts it as rejected in the batch's counts, the ingest run shows the count beside the
others (§4), and a run with a rejected record is not marked ok, so the file-hash check reads
the same file again once the parser is fixed *(2026-11-04, from Lane 2a's review; the
import-everything choice of §8 reaches only what the parser can read)*.

**A play made offline** carries as `ts` the time the device was next online, not its end (Spotify
§1). A row marked `offline` therefore starts at the device's own `offline_timestamp` and has no
observed end. The stamp is in seconds or milliseconds, by its size, and is read to the second, so
that one play starts alike in both. Where it is missing, older than Spotify, or too late for the
play to have ended by `ts`, the row is read like any other *(2026-12-23, before the first real
import)*.

### What the service does with one

In one transaction per draft, or per batch of them:

1. **Drop it** if its `record_key` is already stored: the same record, delivered again. So is
   one whose key changed only because an identifier came or went (below).
2. **Resolve the item**: find the ref, or create the ref and its item from `item_hint`; the same
   for the creators. A ref with no hint creates nothing.
3. **Find the event it also sees** (below), or create one, its `service` from the draft's source.
4. **Store the observation**, and re-resolve the event's columns from all its observations.
5. **Write `catalogue` to the cache**, never to the log (§4).

### Two kinds of duplicate

**The same record, delivered twice**, has the same `record_key`, and step 1 drops it. The key is
the upstream record's, not the path's. Takeout and the Data Portability API are two paths to one
Google store (`01-data-sources-youtube.md` §1, inferred there), so both produce
`google-watch:<video id>@<time>` for the same watch — provided the two give the same `time` to
the millisecond, which the first Portability export beside a Takeout will show. A re-requested
Spotify export repeats every earlier play as `spotify-export:<uri>@<ts>/<ms_played>`. Last.fm's
overlapping reads repeat `lastfm:<artist>|<title>@<start>`. Last.fm occasionally scrobbles one play
twice (Spotify §3, S29): if the two copies carry the same start, the key drops the second. If they
do not, the export's one-to-one pairing leaves the extra one unmatched, and the ingest run counts
it like any other miss (§4).

**What the export's key holds** *(2026-12-23)*. The URI and `ts` are not one play: a device reports
what it played offline together, under one `ts`, and a published history has 324 rows that share
both and differ in how long they played (Spotify §1). So `ms_played` is in the key. A song looped
offline can repeat all three: of the rows in one file that do, each that differs anywhere from
those before it is a play of its own, keyed with its place among them (`#2`, `#3`). A row the same
in every field is one record twice, stored once and counted as `repeated`, apart from `duplicate`,
so a first import shows it. No other field is in the key, `offline_timestamp` included, and `ts`
is there as an instant, not as text: Spotify has changed a field's unit before, and a key that
moved with such a change would store the whole history again.

**A record with no URI or video id has no identifier to key on**, so its key has `-` in that place:
`google-watch:-@<time>` (`docs/reviews/m1-plan/impl-backend-plan.md`, 4b), and the export's alike.
A later delivery can give a record its identifier or take it away: Spotify has filled in rows an
earlier export left blank, and Takeout can drop the link of a video since removed. So step 1 also
drops a draft when an earlier run stored a record of the same stream, start and duration and
exactly one of the two keys has an identifier. A key changes too when another row of the same loop
gains or loses its identifier, because the places move, so a stored record also answers for a row
with its own identifier, start and duration. Each answers for one draft, and for none while its own
key still arrives for the same play. An event stored before its identifier came keeps no item, as
where only the title was missing (§1): giving it one takes a second observation of one stream, or
a replaced one, and ADR-0003 allows neither. The run counts these as `named_later`, but in a loop
as `duplicate` where the new key was another play's before.

**Three limits are accepted** *(2026-12-23)*: places are counted in one file, so of two plays in two
files that share a key, or that differ only in one lacking its identifier, the second is not stored;
the search by start sees one batch at a time, so two plays of one start and duration can be taken
for one where a batch ends between them; and two songs of one moment become three plays if one gains
its identifier in the delivery in which the other loses it.

**The same play, seen by two streams**, arrives as two different records with two keys. Step 3
matches them to one event:

| Pair | Match on | Within (to tune on real data) |
|------|----------|-------------------------------|
| export and Last.fm | title, artist and time | scrobble start within 1 min after `ts − ms_played`, or before it by up to a pause allowance (to tune): every pause moves the export's derived start later than the true one the scrobble saw |
| export and poller | the track URI | the two observed ends (`ended_at`) within 2Δ + 1 min of each other |
| Last.fm and poller | title, artist and time | scrobble start within Δ + 1 min of the poller's |
| Takeout or Portability, and extension | the video id | minutes |

A scrobble's timestamp is "the time the track started playing" (Spotify §3, S30), so it is
compared with a start. How pairs are chosen is ADR-0003's: one-to-one and in order, with Takeout
and Portability counting as one stream. The pairing is in order, not nearest first. When a track
plays twice back to back, one stream's end of the first play sits on the other stream's start of
the second, and nearest first pairs the wrong two. Where two records share no ref — Spotify
relinked the track (Spotify §4, S20), or the record is a Last.fm scrobble, which names no URI
(Spotify §6) — the match falls back to title, artist and time. The export–poller and YouTube
windows are the data-source documents' own (Spotify §4, YouTube §5). The two Last.fm windows are
this model's. All of them are inferences, to be tuned against the owner's first weeks.

**Which observation names the item.** ADR-0003 gives an event the item of the highest-ranked
observation that names one. The rank is the owner's own records first: the export, then Takeout or
Portability, then the extension, then the poller, then a Last.fm scrobble, which names only by
title and artist. It is `impl-backend`'s reading, which the M1 plan confirmed as the specialists' to
make and not the owner's (`docs/reviews/m1-plan/impl-director.md`, under its decision 9): a tunable
rule in `domain/`, like the windows.

### The source cursor

A source cursor is the position up to which a source's records are stored, so the next run asks
only for what is newer: the newest scrobble time, passed as `user.getRecentTracks`'s `from`, or
the Data Portability API's `start_time` (Spotify §3, S31; YouTube §3.2). It lives on the source
row and commits with the observations it covers (ADR-0003). A run stores its drafts oldest
first, so a crash leaves the cursor at the last one stored, and the next run asks for everything
after it. Stored newest first, a crash after the first draft would move the cursor past the
older plays of the same poll, and they would never be asked for again.

File imports have no cursor, because a file is complete and step 1 absorbs the overlap. The
extension pushes, so it has none either. The playback poller's cursor is its open play — item,
start, milliseconds so far, last sample — stored after every sample, so the next run goes on with
it.

**How the poller's play opens and closes** *(2026-12-23, Lane 4d; the numbers are worked through in
`docs/reviews/m1-lane-4d/impl-backend.md`)*. It opens at the first sample that finds its item
playing, and began as long before as its position says, but never before the last sample. An item
further in than the time since then, with five seconds allowed for a slow answer, was resumed in its
middle: at Spotify's `timestamp`, when the playback last changed, if that lies between the two
samples, else at this one, with nothing heard yet. After a sample at which nothing played, a
`timestamp` later than the start its position gives means the same. Between two samples it grows by
what its position moved, never by more than the clock did, so a pause adds nothing and a jump adds
only the time that passed. A pause, however long, leaves it open; if the position moved in one, that
counts as played where there was time to play it, and as a jump, which adds nothing, where not. It
closes when another item plays, when nothing does, or when the same item starts again near its end,
and it is stored then, once. Two samples more than six minutes apart did not watch what lay between,
as when the PC slept: the play closes at the last moment it was seen, and what plays now is a new
one. If it went on elsewhere meanwhile, the export has one record where the poller has two plays; it
replaces the later one, and the earlier stays as a miss (§4).

The Spotify sign-in date, which starts a six-month clock (Spotify §2, S13), is kept with the tokens.
Those are secrets and belong in none of these tables: they live in a file beside `.env`.

## 3. Identity across sources

**One item per source identity, merged only on an identifier the service gives, never across
services.** The owner chose no cross-service merging on 2026-09-23, with
[ADR-0003](adr/0003-the-ingestion-seam.md)'s acceptance.

- **The same ref is the same item, always.** A Spotify track, episode or chapter URI; a YouTube
  video id.
- **Two Spotify track URIs with the same ISRC are one item.** Relinking, reissues and regional
  editions give one recording several URIs (Spotify §1, §4). The export has no ISRC (S5, S34).
  The API's track object carries it in `external_ids`, restored in March 2026 (S21). It comes
  free with every play the poller sees; for export-only tracks it costs one `GET /tracks/{id}`
  each, which the poller's app makes. Without the poller there are no ISRCs, and no merges:
  relinked URIs stay two items, which splits a song's totals and loses no play. Until an ISRC
  arrives, the two URIs are two items. When it arrives, the second ref is
  re-pointed, its events are re-resolved, and the empty item is deleted. The merge is the
  tracker's own conclusion and stays. The ISRC is catalogue data and lives in the cache (§4),
  which may already have deleted the row an earlier URI's ISRC was in. So when a URI's ISRC
  arrives, the ISRCs of the items that share its title and album artist in the owner's records
  are fetched again and compared. That is usually none or one request, and it is the only way a
  relinked URI that turns up months later still finds its item. Whether a merge prompted by API
  data outlives a Spotify disconnect is one of the readings Spotify §6 leaves open; if it does
  not, the disconnect splits the ISRC merges too.
- **A Last.fm scrobble names a track by title and artist only**, so its ref is a name ref,
  `lastfm:track`. That ref points at the item an export already named with the same title and
  album artist, when exactly one did, and otherwise at a stand-in item. When the export arrives,
  precedence gives the event the export's item. The name ref moves there too, if that is still the
  one item of the name, and takes its other scrobbles with it; a stand-in left with nothing is
  deleted. Until an export covers one of the track's scrobbles, they stay on the stand-in, apart
  from the track's older exported plays *(2026-12-16, from Lane 2b's review)*. A name ref never re-points a URI ref, so no two Spotify items are ever merged on a
  name.
- **A merge can be split.** Every observation keeps the ref it was stored with, so a wrong merge is
  undone by re-pointing that ref and re-resolving its events. What does not split mechanically is an
  atlas row on the merged item (§8).

**Kept as two:**

- **The same song on Spotify and on YouTube Music.** No identifier joins them: none of the fields
  the YouTube document lists for `videos.list` is an ISRC (§4 there). A match on title and artist
  would be wrong often enough to corrupt the totals it merges. Kept apart, "how long on Spotify,
  how long on YouTube" stays answerable. The atlas can group them as a *work* later (§6).
- **A music video and its "Artist - Topic" upload** (YouTube §2, S13): two video ids, two items.
- **A remaster and its original**, when Spotify gives them different ISRCs, as it usually does.
- **A Spotify artist and the same artist's YouTube channel**: two creators, for the same reasons.

**The exception: creators known only by name.** The export names a track's creator only by the
album artist's name (Spotify §1, S34), and artist URIs are cache (§1). So the durable Spotify
creator is that name, a ref of last resort, `spotify:artist-name`, and it is what totals by
artist read. A featured artist is known only while the cache holds the track.
Two artists who share a name are one creator; the owner can correct that by hand, because an
item–creator link the owner sets is the owner's own record. Nothing sets one yet, and no column
says who set a credit, so until one does the next export play of the item replaces it
*(2026-12-16, from Lane 2b's review)*. A podcast's show is handled the same
way.

## 4. The enrichment cache, and what each service's terms allow

The line has three sides:

- **The owner's own records of their own activity are the log**, kept for the log's life: the
  Spotify export, Takeout, the Data Portability archive, and what the extension observes.
- **What a catalogue said about an item is the cache**: the YouTube Data API's `videos.list`,
  Spotify's `GET /tracks/{id}`, and the track objects inside Spotify's player responses.
- **The owner's Spotify plays as a live source reported them** — Last.fm's scrobbles and the
  Web API poller's observations — are in the log only until the export re-sources them (below).

The cache has one row per item ref, because a catalogue answers per identifier and two refs
merged into one item may differ in length. A row holds: its source, `fetched_at`, a status
(found, not found), `length_ms` as a column because totals read it, and a JSON payload for the
rest — category, ISRC, per-track artists, publish date.

| | YouTube Data API | Spotify Web API |
|-|------------------|-----------------|
| The rule | 30 days, then delete or refresh | not indefinitely; kept current; no period |
| Rows kept | every video the log names | only while an event or an ISRC check needs one |
| Refreshed | daily, rows over 25 days, 50 ids a call | by each live play; else one call per track |
| Deleted | at 30 days unless refreshed | once not needed; at 30 days unless refreshed |
| As a set | — | within 5 days of a disconnect, with its plays |

### YouTube: thirty days

YouTube's developer policies allow API data to be stored "not longer than 30 calendar days",
after which it is deleted or refreshed (YouTube §4, S27, verified 2026-09-23). It is honoured
three ways, and by the backups below:

- **Refresh**: a daily job re-fetches every row older than 25 days, 50 ids a call. That is 1,000
  units a month per 50,000 videos, a tenth of one day's quota (YouTube §4).
- **Delete**: a row not refreshed by day 30 — the video is gone, or the API was down for days —
  is deleted, not left stale.
- **Read**: a read treats any row older than 30 days as absent, so a stuck job cannot put
  expired data on a page.

Title, channel name and channel id are not in the cache: they come from the owner's own Takeout
record, which the YouTube document infers may be kept permanently (§4 there, inferred).

**Inherited from Data Portability.** Its policy requires encryption at rest and use limited to
features the user sees (YouTube §3.2, S23). If it becomes the capture path, the first is a
requirement on the host Q-E chooses.

### Spotify: not indefinitely, kept current, deletable as a set

Spotify's Developer Terms (version 10, effective 15 May 2025) were read for the Spotify document's
§6 (S38, S39; a reading, not legal advice). "Spotify Content" covers the catalogue facts and the
listening events the poller captures alike, and the events are also "Spotify Personal Data"
(S38 §II, Appendix A §1). *Spotify replaced these terms in December 2026, and the storage clause
is stricter now; Spotify §6 has what each clause says today. This section still argues from the
version of May 2025, and what the change means for the model is open.* Three clauses shape the
model:

- "Do not store Spotify Content indefinitely", and use "reasonable efforts to ensure that any
  data you display to users is the most up to date data available [...] and to delete older
  data" (S38 §IV). **No period is given**, unlike YouTube's 30 days.
- When the user disconnects, the app deletes that user's Spotify Personal Data "within five (5)
  days" (S38 §V; Appendix A §5(c)), and it must offer "a working and easily accessible mechanism
  to disconnect" (S38 §V). On termination it deletes all Spotify Content "obtained through use
  of the Spotify Platform" (S38 §IX).
- The export does not come through the Platform — the APIs, SDKs and widgets — but from the
  privacy page, as the owner's right of access and portability (GDPR Article 20, S41). So its
  fields may be durable columns of the log. This is an inference, because the definition of
  Spotify Content ends "or by Spotify", which read literally covers the export (Spotify §6).

Read whole, the Developer Policy's §III goes further. On its text, both its analysis clause
("derived listenership metrics") and its integration clause ("integrated with streams or content
from another service") plausibly reach this tracker's totals and its timeline beside YouTube
(Spotify §6; S39 §III, S44). The research therefore names a path that avoids Spotify's developer
terms entirely: no Spotify app, the export for the record, and Last.fm for the live tail.

**The owner's choice, 2026-09-23: both.** The export is the record. Last.fm is the live tail and
the backbone, and it must work with no Spotify app at all. The Web API's playback poller is an
optional source on top, for measured listening time, and the owner accepts the policy risk for
it. The log must not depend on the poller: without it, the export and Last.fm still give every
play, with the durations arriving when the export does. Both live sources are re-sourced to the
export.

What the model does with that:

- **Catalogue facts** are cache, as for YouTube, but kept only while something needs them: the
  length of a `to_end` event the export has not yet re-sourced, or an ISRC comparison (§3). They
  exist only while the poller runs. The poller returns a full track object, and the adapter
  splits it: the URI and the play's times go into the observation, the track's length, ISRC and
  artists into the cache. Every play the poller sees therefore refreshes its track's row at no
  extra request. Without the poller, a scrobble's `to_end` event has no length and reads as
  unknown until the export measures it. A row still needed after 25 days is re-fetched, at one
  request per track (Spotify §2, S19) and within a quota one tool exhausted at about 600 a day
  (S28). A row no longer needed is deleted, and any row is deleted at 30 days unless refreshed.
  Thirty days is the model's reading of "kept current", not Spotify's number.
- **Live plays are re-sourced to the export.** An event that holds an export observation holds
  no Web API observation and no scrobble. When the export arrives, the ones already there are
  deleted; one that arrives after the export is not stored. The event's duration, start and item
  then rest on the owner's own record (Spotify §6). The cost is the poller's more exact start and
  its playlist context. A live observation that an export covering its date does not match is
  kept and counted in the ingest run, because a miss is likelier a matching error than a play
  Spotify forgot. A refused play leaves no trace, so when a short track loops where the export
  ends, plays that arrive in separate batches can all be refused against one export play; the
  next export restores them *(2026-12-16, from Lane 2b's review)*. Until the next export arrives,
  the weeks since the last one rest on live data.
- **Deletable as a set.** Every row a Spotify Web API source supplied is deleted in one
  transaction: its cache rows, its observations, and the events and items left with nothing else.
  That statement is the disconnect mechanism the terms require, and the answer to termination.
  An item an atlas row holds is not left with nothing. It stays, with a placeholder title in
  place of the API's, until an export names it, because the atlas row is the owner's own record.

### Last.fm: the live tail without a Spotify app

The owner connects Spotify to Last.fm, so Last.fm is the Spotify developer, and the tracker reads
the owner's scrobbles under Last.fm's API terms (Spotify §6, S43). Those terms
allow storage and non-commercial use. They cap Last.fm data held at 100 MB, require a credit and
a link to Last.fm, and require deletion on termination. The tail the model holds is weeks of
scrobbles, far below the cap, and it is re-sourced like the Web API's plays. A scrobble has a
start time and names but no URI and no duration. Its basis is `to_end`, inferred from Last.fm's
use of the Web API (Spotify §6), and the owner's first weeks can check that.

### Backups

A database backup holds whatever the log held when it was cut: cache rows past 30 days, and live
plays the export has since replaced. So database backups are kept at most five days, which is
inside both YouTube's 30 days and Spotify's five after a disconnect. What is kept longer is the
plain-format export of the log (00's success criteria). It holds the owner's own records and the
events they resolve, and it leaves out the cache and every live observation by construction.

### What the log never depends on

No event's existence, start, measured duration, item or creator depends on a cache row, or on
the Web API poller. Emptying the cache costs precision: `to_end` and `start_only` events lose
their lengths and read as unknown, and categories disappear. Stopping the poller costs live
measured time and ISRC merges. No play is lost either way. A Spotify disconnect, or leaving
Last.fm, is the one exception: the plays since the last export go with the live data, and return
when the next export arrives.

## 5. Room for the atlas

Every atlas table references the log, and no table of the log references the atlas. M2 adds
tables and alters none. Where an atlas row can point at an item or a creator, it carries two
nullable references and a check that exactly one is set. That keeps the database's referential
integrity, which a generic "target type and id" pair would give up.

**Favourite.** A row per favourited item or creator, with the date it was marked. It is a row, not
a column on the item, so the log's table never learns about the atlas. A favourite the log
already knows points at its item; one nobody played needs an item without events (§6), and Q-H.

**Rating.** One current value per item, dated. Whether past ratings are kept is M2's question.

**Note.** Free text on an item or a creator, dated, several per target. The place for "why this
one" when it is not yet part of a constellation.

**Theme.** A named label applied to many items and creators as they are met: "long-form video
essays", "Berlin techno". It is open-ended, and the atlas browses by it.

**Constellation.** A named, closed set of items and creators, with its reason written down and
often a period: "these three did that thing around then". It is found by theme, by time and by
member. Its members are as often creators as items, because "who were those creators again?"
asks about creators.

**Recommendation list.** Named and ordered, a note per entry, built from the collection, and
shareable read-only by an unguessable link whose token lives on the list.

**Theme and constellation, one thing or two (Q-C).** They share a shape — a named set of items and
creators — but not a meaning: a theme is a label applied as things are met, a constellation a set
assembled for a reason. A recommendation list is the same shape again, ordered. One `collection`
table with a kind and one membership table could hold all three; three tables would each say what
they are. The leaning is one shape, decided at M2 with the screens in view. Neither choice touches
the log.

## 6. Sanity check: a third source, and a fourth

**Websites.** The roadmap's M2 captures "a site or a page with creator and themes": the owner adds
it by hand, and it is an item with no events. A browsing history, from an extension, would add
events. Either way the new things are an item kind, `page`; a ref namespace, `url`; a creator
kind, `site` or `author`; and a source row. The event fits as it is. The start is the visit, and
the duration is either measured (time the tab had focus) or `start_only` (a history entry). A
page has no length, so `start_only` reads as unknown, which is the truth. Two costs land
elsewhere. URL identity is hard — query strings, fragments, redirects, tracking parameters — and
it is the item ref's problem, not the event's. Every page load would be an event, so browsing
might outnumber everything else tenfold. That is still well inside the stack ADR's scale, where a
decade of listening and watching is about half a million events.

**Another music service.** Its export or API becomes new source rows and new ref namespaces. Its
items are tracks with their own `service`, and its creators are artists with their own. Whatever
its records say about duration fits one of the three bases. The one bend: if it gives ISRCs, the
ISRC rule of §3 would suggest merging its tracks with Spotify's, and `item.service` refuses. If
the owner wants a song to total as one across services, that is a *work* above items: a new table
and a reference from the item, a migration of the item table. Merging the items themselves would
move `service` from the item to its refs, and that is the expensive change, because atlas rows
would have to follow (§8).

**Podcasts and audiobooks** are already a test the model passes: the Spotify export holds them
(Spotify §1, S1). They are episode and chapter items, with the show as a creator.

**Last.fm** is the smaller test of a source with names and no identifiers (§3). It costs a name
ref, a match on title, artist and time instead of on a ref, and a stand-in item until an export
names the track. The event table does not notice.

**The answer: yes, the event table survives both without a migration.** What it records of a play is
an item, a service, a start, a duration and a basis. A new source adds no column for them: a new
service is one more value of `service`, and none of them names a format. What a new source costs
lands on the item: a kind, a ref namespace, and identity rules. Those rules — URLs for the web,
cross-service works for music — are where the next source will argue, and neither argument reaches
the event.

## 7. The core tables

The schema is code since 2026-11-04 (issue #17 retired the sketch that argued for it here): each
table's columns, keys, checks and indexes are `api/src/constellate/models/`, created by the
migration chain in `api/alembic/versions/`. What a table is for and what its fields mean is
section 1's; the model class's docstring says what the table guarantees and why. The vocabularies
the log's own columns admit (duration basis, item kind, creator kind, creator role) are
`api/src/constellate/domain/vocab.py`'s; a run's outcome and a cache row's status are enums beside
their tables in `models/`. Each vocabulary's `CHECK` is built from its enum.

## 8. What stays open, and what is expensive to reverse

**Expensive to reverse**, most expensive first:

1. **One event per play, resolved from observations that are kept**: ADR-0003, accepted by the
   owner on 2026-09-23. Its Consequences say what reversing it would cost, and its Alternatives
   say why the other designs lost.
2. **An item is one source identity, merged within a service on ISRC only, never across
   services.** The owner chose no cross-service merging on 2026-09-23. It is cheap to change
   today, because refs make merges reversible. Once atlas rows exist it is expensive: a
   favourite, a rating or a constellation membership on a merged item has no mechanical owner
   when the item splits, and a cross-service merge would reshape every per-service total.

Expensive too, once the first migration has run: the key type, which then rewrites every foreign
key, and which the ask below calls "the hardest thing to change afterwards".

**In between.** The `record_key` scheme: a wrong key silently duplicates or drops records, and
re-keying is a recompute from `raw`. The log–cache line: moving a fact from the log to the cache
later is a purge of the log, so the model errs toward the cache, the cheap side.

**Cheap.** The basis vocabulary, which is recomputed from observations; promoting a `raw` field
to a column; a new source; a new item kind.

**Decided by the owner, 2026-09-23:** ADR-0003 and its amendment; no merging of items across
services; and Spotify's paths (§4). The export is the record, Last.fm is the live tail and the
backbone with no Spotify app, and the Web API poller is optional, on top, for measured time.

**Decided by the owner, 2026-10-19 and 2026-11-03**, each as the ask put it and the option chosen.
The event with no item is the fourth of these, and §1 holds its words.

- **The key type of every table.** 2026-10-19, asked "The key type of every table (issue #10):
  UUIDv7 app-minted as the scaffold ports from the sibling, or bigint identity as docs/02 §7
  sketches? It gates the first migration and is the hardest thing to change afterwards.", chose
  "UUIDv7, app-minted (Recommended)": "Public, stable ids across devices and imports for the atlas
  later; time-ordered so the event index stays local; 16 bytes a row against 8 is nothing at this
  scale. Owned and ids.py stay as ported."
- **An owner column from day one.** 2026-11-03, asked "The owner column from day one (docs/08,
  smaller for later): one user today; the column is cheap now and a migration later. The director
  leans no.", chose "Add it now": "An owner_id on the log tables from the first migration, filled
  with the one owner; costs a column and an index per table, buys nothing until a second user
  exists."
- **The import choices, as a set.** 2026-11-03, asked "docs/02 §8's import choices (issue #21), as
  a set: import every row of an export and filter in totals rather than at import; split YouTube
  Music from YouTube by the export's header; strip ip_addr and keep conn_country; one configured
  time zone for local days; keep header and incognito_mode in raw until a total needs them. Take
  the set, or change one?", chose "Take the set (Recommended)": "All five as the consolidation
  handoff and the director lean; the YouTube Music split and private-session filtering ship after
  M1 as column promotions from raw." The reasons below are this model's, not the owner's words:
  - *Import every row of an export, and filter in totals.* Private-session plays, podcasts,
    audiobooks and Spotify's video plays are all stored. A row dropped at import never returns,
    because a re-offered file is recognised by its hash (§1, Ingest run). This model reads "every
    row" as every play: Takeout's rows marked "From Google Ads" are not watches, and no total could
    filter them, so they stay dropped and counted at import, as `01-data-sources-youtube.md` §2 has
    it, and so are its community posts and "Used …" rows. The ask did not name them.
  - *Split YouTube Music from YouTube by the export's `header`.* After M1, as `header` promoted
    from `raw` (issue #29).
  - *Strip `ip_addr`, keep `conn_country`.* The site never shows `raw`, but the store keeps it for
    years, so `ip_addr` would be personal data at rest for no reader. Any field whose name starts
    with `ip_addr` goes, in case an older export spells it otherwise. `conn_country` stays because
    it is enough to add a zone per event later.
  - *One configured time zone for local days.* The simplest; a zone per event would follow travel.
  - *Keep `header` and `incognito_mode` in `raw` until a total needs them.* Promoting one is a
    migration of one table with no re-import (§1). Until then M1's totals count private-session
    plays and do not split YouTube Music.

**Settled by the director, within the owner's words, 2026-11-04** (issue #28;
`docs/reviews/m1-plan/impl-director-check-3.md` and `impl-director-check-4.md`). Derived, not
decided by the owner: "Add it now" put `owner_id` on "the log tables" and stopped there, and the
issue handed which tables, what the column holds and what uniqueness does with it to the plan's
re-cut.

- **Which tables.** `owner_id` is on the tables whose rows are one owner's own — `event`,
  `observation`, `ingest_run`, `source`, and `auth_session`, M1's sign-in table (ADR-0004),
  because a session is the owner's own, so it carries the column like the four log tables (the
  director, check-4) — and not on what names the world: `item`, `item_ref`, `creator`,
  `creator_ref`, `item_creator`, `catalogue_cache`. "The log tables" is read as the owner's own
  rows, narrower than §3's and §5's use of "the log" for everything that is not the atlas or the
  cache, because a track, its refs and its credits would be the same rows for a second owner, so a
  column on them could hold no one owner; the credit the owner sets by hand (§3) corrects a shared
  row and stays one.
- **What it holds.** One configured owner UUID, read from config when the row is created; no table
  of users ("No accounts beyond that", `docs/00`).
- **Uniqueness stays global**, and what that costs a second owner differs per key.
  `item_ref (namespace, value)` is shared by design: a second owner who played the same track
  would point at the same ref, which is the world row working, not a collision.
  `observation.record_key` is global, so a second owner's record with the very same key — the
  same track in the same second — would be dropped as the same record. `source.key` is global, so
  while the first owner has a `spotify-export` row a second owner can have none, and
  `source.owner_id` sits inert. So the column buys a second owner nothing until a later migration
  makes `source.key` unique per `(owner_id, key)` and `record_key` per owner; the director leaves
  that migration for when a second user arrives, not made now (check-4), and what "Add it now"
  saves then is backfilling the column. The option's "buys nothing until a second user exists" is
  the owner's; that the migration remains is the director's reading, stated here rather than
  papered over.

**Open:**

- **Spotify's terms**: the readings §4 leaves open, and what the terms of December 2026 change
  about them (Spotify §6). The owner accepts that risk for the poller alone.
- **The matching windows**: inferences from the data-source documents, to be tuned on the
  owner's first weeks of data (§2).
- **A play that only a later export names** (§2): whether its event may then take the item, which
  ADR-0003 would have to allow. It matters if an export's `named_later` is ever large.
- **Theme, constellation and list**: one table or three (§5).
- **A work above items**, if the owner later wants one song totalled across services (§6). It
  would group items, and so would not contradict the owner's choice against merging them.
- **Spotify's account-data package** (past year, names only) is not an input. Names are not
  identifiers (Spotify §1), and the extended history covers the same year with URIs.
