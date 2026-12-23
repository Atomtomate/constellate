# M1: the Spotify export, made safe for the owner's real file
**Summary:** Plays that ended in one second are all stored, an offline play starts when its device says, and a later export or Takeout stores nothing twice.
**State:** Open — the PR waits for the coordinator's merge.

## What was done

The export's key, the start of an offline play, one rule for a record that gains or loses its identifier (Spotify and YouTube alike), a candidate read that leaves a stream's own events alone, and the item of an untitled row whose track the log has. `docs/02` §2 has the rules and why. Nothing real is stored yet, so no stored key changes.

## How it was verified

With invented rows, on SQLite here and on Postgres in CI. Each rule was broken once on purpose, 38 breaks: a test failed for 37, and the last changes a count and no stored play. Every pattern of an offline loop with 2 to 5 rows, each with and without its URI in either of two exports, is stored once. Of the four offline rows S4 prints, three come out end to start. A 200-row file spread over 6,000 stored plays read 0 events instead of 5,971.

## The first real import

- Into an empty store, `duplicate` and `named_later` must be absent for every file. Either can be a play that was dropped because another file holds one like it, so look it up in the file before the import is kept. `repeated` counts rows that are equal in every field.
- Plays kept apart by their place only: `select count(*) from observation where record_key like 'spotify-export:%#%'`.
- Plays with a URI and no title that found no item: `select count(*) from observation where item_ref_id is null and record_key like 'spotify-export:spotify:%'`.
- Is the offline stamp a start? `select raw->>'offline_timestamp', count(*) from observation where ended_at is null and record_key like 'spotify-export:%' group by 1 having count(*) > 1`. Many plays under one stamp would mean it marks when offline mode began, and the start must be derived again from `raw`. Two plays of one song from one offline session, one in each of two files, can then have been taken for one (the second review, finding 1).
- Was the device's clock right? `select raw->>'ts', started_at from observation where ended_at is null and record_key like 'spotify-export:%' order by (raw->>'ts')::timestamptz - started_at desc limit 20`. A stamp years before its `ts` dates the play wrongly.

## What remains open

- Where one export's files meet, the second of two plays alike can be missed (`docs/02` §2), as one was in each of two invented histories of about 60,000 plays; it stays so, because one play in 60,000 changes neither a list to choose from nor a pattern.
- A play whose identifier only a later export has keeps no item (`docs/02` §8).
- One listen that an export holds under two `ts` is still two plays; the coordinator counts those on the real file first.
