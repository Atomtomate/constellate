# Where things stand

*2026-12-23. One page, overwritten: what is true now and is no change of its own. What was done is in
the pull requests (`git log`), what is planned in [07](07-roadmap.md), what is undecided in
[08](08-open-questions.md). A line that no longer holds is deleted, not marked.*

## Now

- **The collection's form** is worked out by the owner in a session of its own. No screen and no table
  of the collection is built before it is settled.
- **How the collection is stored** is proposed in #74, which is being reworked.
- **The log rests.** What is built stays, no real file is imported into it. Whether it goes for good is
  asked once the collection's first version is in use.
- **Recording is closed**: #59, #62 and #64 were not merged. Their branches stay. The issues #11 to #14
  and #45 belong to it, and nobody works on them.

- **The `manager`'s last digest** is of 2026-12-23 and read `main` up to `7bbf8d6`.

## To do, not urgent

- ADR-0003 needs a dated revision for #60, which nobody has written: an offline play starts at the
  device's stamp, and a record whose identifier changed is known by its start and length.
- What a sum of YouTube's video lengths may show under its policy (III.E.4.h) is the owner's to decide
  before the totals are used; `repos/totals.py` adds them up today (digest of 2026-12-23).
- `api/src/constellate/main.py` sets `root_path`, which FastAPI calls deprecated.
- The collection's routes take more than the 4 KiB a request may have today (`MAX_BODY_BYTES`).
- The first version of the collection needs an export and a backup: today's export writes plays only.
- When Spotify's file arrives, around 2027-01-22, it is checked in a database that is thrown away (#15).
- `scripts/hook_stop.py` does nothing and goes once no session from before 2026-12-24 is running.

## Known and left

- A zip cut short by a broken download is read as JSON, and its failed run names no file.
- What YouTube answers for a removed video is not known. As an error it would stop the lengths command
  at that call every day (`docs/01-data-sources-youtube.md` §4).
- One play in about 60,000 can be missed where two files of one Spotify export meet
  (`docs/02-domain-model.md` §2).
