# 08 — Open Questions

> **Exploratory plan.** Answered questions move to the bottom rather than being deleted.

*Last updated: 2026-12-23*

## Still open

The system's own open questions, the way in and the first topic among them, are one list in
[`reviews/system-shape/shape.md`](reviews/system-shape/shape.md); the ones below stay here.
Since 2026-12-27 what is open about how the projects fit together is
[the general design's list](design/general.md#open-on-purpose), which goes first where both name it.

### Q-E — Where does it run?

**The machine is open again, the store is not** *(2026-12-23)*. The owner decided that the
collection lives in the database service, Postgres, and not in a single file. The owner offered a
server they already rent, which would keep the site open while the PC is off, so the coordinator
reopened the question. What it is and whether this fits on it is being looked at; the answer
replaces the one below, the address with it. Until then nothing is set up on either machine.

**The answer it replaces, for the store** *(2026-10-19)*. The owner, asked "Q-E's store half, due
before the first migration ends the free switch to SQLite: where does Postgres run for the owner's
own data? (The public URL and the rig's proxy can stay open.)", chose "The sibling PC, as a
service (Recommended)": "The same machine the boardgame tracker's Postgres already runs on,
Postgres installed as a Windows service rather than Docker so it survives reboots unattended; the
scheduled poller runs there too." No ADR: ADR-0002 already requires "a service that starts with
the machine, wherever Q-E puts it", so the store stays Postgres and its SQLite fallback falls
away. That half stands; the machine in it does not.

**What the chosen host must still show**, for what the decisions so far require of it:

- **Database backups under the rule of `02-domain-model.md` §4**, which the owner's own entries
  change.
- **From M3, the calendar's feed reachable from the internet**, because Proton Calendar and
  Google Calendar fetch a subscribed calendar from their own servers (the calendar idea's
  "How it fits the model", inferred there).

### Q-F — What is "a system of apps"?

A phone app; a browser extension; a desktop app. Since the owner wants nothing recorded
*(2026-12-23)*, the coordinator reads each as a way to **add** what they are looking at. Each is a
different cost, and none is designed until the website is in use (M5). Adding from the phone's Share
button, which the owner chose, is M2's: a website installed on the phone can receive a share without
an app of its own. The owner added the same day that dressing the collection up as an app is of
little use, because only they use it. Whether M5 is still wanted is asked once the website is in
use. *Answered in part on 2026-12-25:* [ADR-0006](adr/0006-a-core-with-topic-services.md), point 13.

**Deferred here, 2026-11-04: how a client that is not a browser presents a credential.** ADR-0004
gives the browser an HttpOnly session cookie and leaves this undecided ("Not decided here"). PR
#27's direction review leaned to deciding it with the extension, and the M1 plan's re-cut
(`reviews/m1-plan/impl-director-check-3.md`) deferred it so: the director's call, not the owner's.
The one constraint Lane 3 carries meanwhile is that a session is found by its token, and the
cookie is only the browser's way of carrying it, so a token borne in a header later is additive
and needs no migration.

### Q-G — What does the calendar add to the model?

The calendar (M3) brings what the log has never held: a future-dated **occasion**, a concert
or a release. It is not a log event — it has not happened, nobody measured it, and its date
moves — and it references a creator (a concert) or an item (a release). Whether it is one noun
or two, and what the ICS feed reads, is decided with `02-domain-model.md`'s revision when M3
starts. The argument so far is the idea file's "How it fits the model" and "Open questions"
([`ideas/concert-and-release-calendar.md`](ideas/concert-and-release-calendar.md)).

### Q-H — Where do title and creator of an entry nobody played come from?

The owner adds an artist or a channel they found, by sharing a link. The model takes a title only
from the services' files and never from a catalogue lookup, whose facts it deletes after 30 days
(`02-domain-model.md` §1, §4). Either the owner's own entry holds the name, filled in from the
shared link and confirmed by them, or it is looked up again whenever it is shown. The coordinator
leans to the first: it is then the owner's record, and survives the service. It decides M2's first
table.

### Q-I — How is the collection's data structured?

**The owner decided on 2026-12-23 that the collection is stored on its own, apart from the log.**
They may put a band's Spotify page and its YouTube channel into one entry themselves; a program
still never guesses that two things are the same. Still open is the inside: what matters most is
data that is kept in fields and kept up, each type of media has fields of its own, and no core
common to all types is seen yet. It is designed in the knowledge base's repository, which holds the
collection since 2026-12-27; an earlier proposal, #74, was closed on 2026-12-28. What led here:

`02-domain-model.md` §5 has every atlas table reference the log's items and creators. That was
settled for an atlas over a full log. Against it now: an entry needs no play, an import can delete
a creator, the same files give every row a new id, and one entry may hold an artist and their
channel, which the log never merges. The coordinator leans to tables of its own; the reviewer is
preparing it.

### Q-K — What may the totals add up of YouTube's video lengths?

`repos/totals.py` sums lengths fetched from YouTube. The digest of 2026-12-23 names a clause of
YouTube's policy (III.E.4.h) on figures derived from its data, which `01-data-sources-youtube.md`
lacks and which has not been read again since. Nothing real is in the totals, so it waits until
somebody wants to use them.

---

## Answered

**Q-J — Does the website stay a project of its own?** → **Yes** *(2026-12-23)*. The owner wants
other programs to be able to use the backend too, and no single program that grows with every
addition. ADR-0002 and the standing constraint stand: every
client consumes the contract on equal terms. The alternative, pages served by the API itself, was
tried in about 330 lines on the branch `claude/review-trials` and is not taken up.
*Revised 2026-12-25 by ADR-0006, which the owner accepted:* the reason stands for every service,
each with its own contract; the main client is
[ADR-0006](adr/0006-a-core-with-topic-services.md), point 13.

**Q-A — Is the name Constellate?** → **Yes** *(2026-09-23)*. Confirmed by the owner the
day the repository was created; the alternatives offered were Fundgrube, Mixtape,
Wunderkammer and Cairn. No ADR: a name decides nothing an ADR would.

**Q-B — Which stack?** → **The sibling's stack** *(2026-09-23)* → ADR-0002. The board-game
tracker's FastAPI, SQLAlchemy, Alembic and Postgres, with a committed OpenAPI contract and a
React + Vite + TypeScript client; the poller a one-shot command fired by the OS scheduler.
Chosen by the owner over a Python-only stack with pages rendered on the server, TypeScript end
to end, and the same stack on SQLite, chiefly because the fleet's file-ownership map for it is
already proven. The map is in `.claude/agents.local.md`; where the store runs is Q-E's.
*Superseded 2026-12-25 by ADR-0006*, accepted by the owner: a core with topic services, a language
per part; this stack stays as the history-files service.

**Q-C — What is the domain model?** → **One event per play, resolved from kept observations;
one item per source identity** *(2026-09-23)* → ADR-0003. The model is
[`02-domain-model.md`](02-domain-model.md). Every source's record of a play is an immutable
observation, and the play is one event whose item, start and duration are resolved from its
observations by precedence. An event references its item rather than copying it; a creator is
not an item; a theme and a constellation share a shape, not a meaning. Items are kept per
source identity, merged within a service only on an identifier it gives (a Spotify ISRC) and
never across services, the owner's choice of 2026-09-23. What the model leaves open is its §8.

**Q-D — How does the history get out of Spotify and YouTube?** → **The two research documents'
paths, Spotify's as the owner chose them** *(2026-09-23; Premium confirmed 2026-10-05)*. The
documents are [`01-data-sources-spotify.md`](01-data-sources-spotify.md) and
[`01-data-sources-youtube.md`](01-data-sources-youtube.md). **Spotify**, as the owner chose: the
extended streaming-history export is the record; Last.fm's scrobbles of Spotify are the live tail
and the backbone, which work with no Spotify app; the Web API playback poller is optional on top,
for measured listened time, its policy risk accepted. The log never depends on the poller.
**YouTube**, the research's recommendation, which no owner decision has changed: Takeout is the
backfill, the Data Portability API the daily capture (scheduled Takeout if its spike fails),
`videos.list` gives lengths as a cache refreshed within 30 days, and a browser extension comes
later, only for seconds watched on desktop — sooner if the spike fails, since scheduled Takeout
runs up to a month late (Q-F). "How long" is time actually played where a source measures it, and
each event's basis says when it is not (`02-domain-model.md` §1). No ADR: each path is a source
adapter under ADR-0003's seam. **Narrowed on 2026-12-23**. The owner wants nothing recorded, the
history files kept to choose from, and no app registered with Spotify. The coordinator reads this
as the two files only, Spotify's extended history and Google Takeout: Last.fm, the poller, the
daily capture and the extension are set aside. It replaces the owner's earlier choice of the same
day, every live Spotify path offered (`handoffs/2026-12-23-m1-poll-driver.md`). ADR-0002 and
ADR-0003 are revised to it.

**Does the log need an owner column from day one?** → **Yes** *(2026-11-03)*. The owner chose "Add
it now", against the director's leaning; [`02-domain-model.md`](02-domain-model.md) §8 quotes the
ask and what it costs, and its §8 states which tables carry it, what it holds and what uniqueness
does with it, settled by the director within the owner's words (2026-11-04). No ADR: none rules
the column out, and `00-vision-and-scope.md` defers multiple users, not the column.

**Should the generic record scripts move into the fleet repository?** → **Most are gone instead**
*(2026-12-23)*. The owner decided on one text per change, and the scripts that compared the three
went with the other two. The six that remain are this repository's own. ADR-0001 is revised to it.
