# ADR-0005 — The collection has its own tables, and what a kind asks for is data

- **Status:** Proposed
- **Date:** 2026-12-23

## Context

The owner collects artists and channels by hand, then videos, songs and websites
(`docs/00-vision-and-scope.md`). What they write down differs per kind of thing, and they change
that themselves. The owner decided on 2026-12-23 that an entry has the details of its kind, that one
entry alone can have details of its own as well, and that a detail taken away is hidden with what was
written, and comes back with it. Which tables hold this is open, as Q-I in
`docs/08-open-questions.md`; this ADR proposes an answer.

`docs/02-domain-model.md` §5 planned the atlas as rows that point at the record's items and
creators. Three things observed since speak against it:

- **An import can delete what an entry points at.** When a Spotify file credits a known song to
  another name, the old creator is deleted once no item credits it
  (`api/src/constellate/repos/items.py`, `replace_credits`). Tried with each delete rule: the entry
  is deleted with it, is emptied, or the import fails for good.
- **The record cannot hold what is collected.** It has no kind for a website, a creator belongs to
  exactly one service, and a Spotify import overwrites a corrected title.
- **The record stays empty, and may go.** The real history files are not imported into it (the owner,
  2026-12-23), so it holds no artist to point at. It also makes new ids at every import, so an entry
  that knew only a row's id would be lost when the record is filled afresh.

## Decision

**The collection gets tables of its own, with no foreign key to the record. A kind and the details
it asks for are rows the owner edits, and what they write under a detail is one row that names the
detail by its id.**

| Table | Holds |
|-------|-------|
| `kind` | A kind of thing, named by the owner. |
| `detail` | Something asked for by one kind, or by one entry alone: its name, its type (words, date, stars), and whether it is still asked for. |
| `entry` | One thing the owner chose: its kind, its name, their words. The name is the owner's own text, which is Q-H as leaned. |
| `entry_link` | An address of an entry: as it was shared, and as namespace and value to compare it by. The name a history file uses for an artist is kept here too. One address belongs to one entry; one entry has as many as it needs. |
| `entry_detail` | What is written under one detail of one entry, as text. |
| `theme`, `entry_theme` | A theme with its name, and which entries have it. Renaming one changes one row. |

Four rules keep what was written:

1. **Renaming changes one name** and no entry.
2. **Taking a detail away clears "asked for"** and deletes nothing. Putting it back sets it again.
   The database refuses to delete a detail under which something is written.
3. **A save changes only the details its form showed.** One that is missing from the form keeps its
   value, so a form opened before a change to the kind wipes nothing. A form that is older than the
   stored entry is refused, because its words would replace newer ones.
4. **An entry that changes its kind keeps every value.** What the new kind does not ask for is
   hidden like a detail taken away, and is back when the kind is. The same holds for what is typed
   under one kind before another is chosen and the entry saved.

A detail names either a kind or an entry, never both, and the database checks it. Tried on SQLite and
Postgres: deleting an entry takes its own details with it, and nothing of another entry. A detail that
proves useful for one band becomes one for all bands by changing that row; the text stays.

**Nothing is merged across services in the record, and this does not change it.** That rule
(`docs/02-domain-model.md` §3, the owner, 2026-09-23) stops a program from deciding, by a name, that
two items are the same, which would corrupt the totals. An entry is not an item. The owner puts an
artist's Spotify page and their channel on one entry themselves, no total reads it, and taking a link
off undoes it. That the rule is about the record only is this ADR's reading, and the owner confirms
it by accepting.

## Consequences

- An import, and the removal of the record, cannot touch an entry. Neither side knows the other;
  what was picked from the history is recognised by what `entry_link` holds. A YouTube channel is there
  by its id. Spotify's file names an artist and gives no address, so picking one stores that name.
- A new kind or detail is typed by the owner, with no migration and no release.
- A value is text, checked against its detail's type when it is saved. The database does not check
  that a date is a date.
- The type of a detail is fixed when it is made. Another type is another detail.
- A kind's detail belongs to that kind, so "My rating" of a channel and of a band are two. "Everything
  I rated five" searches every detail of the type stars, whatever its name.
- The address as shared is kept because reading it can go wrong. The trial's reader cut everything
  after a `#`, so two pages of one site became one.
- **Shared and picked, one thing can become two entries.** A Spotify artist is shared with an id and
  picked by name; a channel is shared as `@name` and picked by id. Nothing joins them but the owner,
  who puts both on one entry. The form can say that an entry of the same name exists.
- `docs/02-domain-model.md` §5 also has a dated rating and several dated notes. An entry has one text
  and one value per detail, without dates. Constellations and recommendation lists point at entries,
  and their tables are M4's to decide.
- `entry` and `kind` carry `owner_id`, like the owner's other rows (`docs/02-domain-model.md` §8).
- The first version needs an export of these tables and a backup: today's export writes plays only,
  and no file can bring back what the owner typed.
- **On acceptance** these change: the root `CLAUDE.md`, whose "No item is merged across services"
  gains "in the record", and the overlay's checklist with it; `docs/02-domain-model.md` §3 the same
  way, §5 to these tables, §6 where a website is an item, and §8's open question on themes; ADR-0003
  by a dated note; and Q-H and Q-I close.

**What it costs to change later.** Joining two details into one is an update of rows, with a choice
wherever one entry has both. Moving the values into one JSON column is one migration. Going back to
the record's tables would mean splitting every entry with links to two services, and is the one
expensive way.

## Alternatives considered

- **One detail shared by several kinds.** The agent that argued the other side wanted this: a rating
  would stay in view when a channel becomes a band. Lost because a rename for one kind would then
  rename it for all, while the kinds are meant to differ. Joining details later is cheap, see above.
- **The record's five tables, with the import repaired.** Finds an imported artist without a
  comparison, and needs no second set of tables. Lost on the three observations above: each repair
  makes the import path know about the collection.
- **One JSON column of values on the entry.** One table fewer, and renaming is as safe when the keys
  are ids. Lost because the database can no longer refuse the loss of a detail that is in use.
- **A column per detail.** Every change by the owner would be a migration.
- **Details keyed by their name.** A rename would have to rewrite every entry.
