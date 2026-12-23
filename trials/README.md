# Trials of 23 December 2026

Evidence for two decisions of the owner: whether the log of single plays stays, and whether one
database file is enough. This branch is never merged. All data is invented.

The patches apply to e98dd0d, not to a later `main`. To rebuild a trial:

```
git worktree add <folder> e98dd0d
git show origin/claude/review-trials:trials/patches/without-the-log.patch | git apply --index
```

"The log" is every stored single play with its import, matching, totals and timeline. "The list" is
one row per title and year, made from the history files, to choose from.

## Patches

| Patch | Goes on | What it is | Result |
|---|---|---|---|
| `without-the-log` | e98dd0d | The log out, the list in | 183 API and 52 website tests pass; hand-written lines 13,809 to 6,788 |
| `list-only-adds` | `without-the-log` | Repairs faults 2 and 4 below | Every case in `scripts/list/lose.py` passes; the list's own test expects the old behaviour |
| `list-one-row-per-play` | `without-the-log` | The list keeps every play, with the readers of #60 | 59 lines more than the list; lists read in 0.1 to 0.6 s |
| `first-version` | e98dd0d | A first collection beside the log: an artist or channel by its link, with own words | 291 hand-written lines |
| `own-tables-beside-the-log` | e98dd0d, and `main` at 11bb173 | The API half of a first collection with tables of its own, the log untouched | Unfinished: 461 API tests pass, 3 fail |
| `log-out-later` | `first-version` | The log out after the collection has begun | 184 API and 56 website tests pass |
| `one-file-with-the-log` | e98dd0d | SQLite as the only database, log included | 23 files, 105 lines in, 398 out |
| `leaner/1` to `leaner/5` | `without-the-log`, in order | A second trial that drops more, see below | 110 API tests pass at the end; 4,859 hand-written lines |

`without-the-log` is a trial, not a pull request. Its known faults:

1. It fails two checks of the build: the layering (`routers/candidates.py` line 11) and the
   committed contract, which it did not regenerate.
2. A new file replaces everything of its service. A second YouTube account's file erases the first
   one's titles, and a later file without the old years drops them.
3. The list's query selects the title but groups by the address only. Postgres refuses that by its
   manual; all tests ran on SQLite.
4. The list keeps a channel's name but not its id, so two channels of one name become one.

`own-tables-beside-the-log` fits the path of 23 December, the collection first and the log left as it
is. One table of entries and one of their links, neither pointing at the log, so no import can reach
a review. The three failing tests list tables and revisions by name and need the new ones. It also
fails the layering and the contract check, and it has no page yet. The same agent wrote it as the
trial below.

`leaner` is the work of an agent that argued for dropping more. Only its last state was tested
again. In order: YouTube details out (159 tests, 6,069 lines); one small reader instead of two (the
same list, row for row, on every input tried); one table of entries instead of the five tables for
items and creators, with the first step on it; one database file; and the first step as pages from
the API, without a separate website.

`kinds-both-ways` goes on `leaner/5`: kinds that ask for their own details, once as pages from the
API and once in React, on one backend. Evidence for the open questions Q-I and Q-J, not a base to build on: 20
of 110 API tests fail, because they expect the older entry, and there is no migration. The generated
contract and types are left out; make them with `api/scripts/export_openapi.py` and
`npm run generate:api-types`. `scripts/kinds/` holds the walks at a phone's width, with paths of the
machine they ran on. Known faults: a form from an old state overwrites newer words, what was typed under
one kind is dropped when another is chosen before saving, `#` and `?flag` are cut from web addresses,
the kinds page shows no error, and the list stops at 200.

| Question | Script | Result |
|---|---|---|
| Is a text lost when saving fails? | `kinds/lose.js` | In plain pages yes, offline and signed out; not with the 17 lines of `save.js`, and not in React |
| Do rename, take away, put back and another kind keep what was written? | `kinds/probe.py` | Yes, with one row per value |
| Can one entry have details of its own? | `kinds/own.py`, `kinds/own.sql` | Yes, on SQLite and Postgres 17 |

## What was measured

Run on one PC with other work going on, so times are rough.

| Question | Script | Result |
|---|---|---|
| Do patterns need the log? | `patterns.py` | No. 210,000 plays read from the files in 9.8 s; evenings, seasons and strongest months per creator in 0.3 s. The reader in `leaner/2` needs 1.9 s |
| Do overlapping files count twice? | `overlap.py` | No, by the readers' own `record_key` |
| Can the log go later? | `log-out-later.patch` | Yes. 7 conflicts in 5 files that list names, one migration. With 10,000 plays and one review inside, the artist, its link and the review stayed |
| What does an import into the log cost? | `imp_speed.py` | 10,000 records in 24 s and 22 MB, so about 8 minutes and 460 MB for 210,000 (calculated) |
| What does the list cost? | `pick_speed.py` | 210,000 plays in 13.2 s, 66,734 titles, 25 MB; a page in 18 to 193 ms |
| Is the collection safe on the log's tables? | `trap.py CASCADE`, `trap.py RESTRICT` | No. An artist renamed on Spotify is deleted by the next import together with the review on it, or the import fails |
| Is one file fast enough with the log? | `reads2.py` | 500,000 plays: newest 50 in 27 ms, top artists of all time in 3 s, months of ten years in 6 s |

One database file holds under these conditions, each tried in `scripts/one-file/`:

- No write-ahead mode. With it, a plain copy of the file lacked up to 106 of 106 new entries;
  without it, 150 of 150 copies were complete.
- The file lies outside every checkout, under a full path. `git clean -fdX` and
  `git worktree remove` both deleted it without a word.
- The time of an entry is set in Python. Otherwise "newest first" never gets past its first page.
- Search compares folded names. SQLite does not find "Die Ärzte" for "ärzte".
- Each migration is one transaction and never runs with foreign keys on through the app's engine;
  that deleted 2,000 notes.

## Scripts

`make_export.py` and `make_takeout.py` write the invented histories (150,000 plays and 60,000
watches, seed 7). The others expect them in `hist/sp` and `hist/yt` beside the scripts, smaller ones
in `hist/s1` and `hist/y1` (6,000 and 4,000), and the trial's `api/src` on `PYTHONPATH`. `scripts/list/` and
`scripts/one-file/` came from the agents that argued against the trials and expect their own
folders. `scripts/record/` holds the two small checks meant to replace most of the record scripts;
they stumble over the ADR template, Parked ADRs, ADR numbers ending in 0, and a checkout without
the fleet, `node_modules` or `origin/main`.
