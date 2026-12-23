# The companion app is planned, and waits for the owner's yes to its core
**Summary:** `docs/ideas/companion-app.md` plans one app for Windows and Android on a common core; YouTube on the phone is built first, and nothing is registered with Spotify.
**State:** Open — the core is not agreed, so no ADR and no code.

## What was done

An idea file, with its row in `docs/ideas/README.md`. It holds the owner's words, the core's parts,
the two apps, the order of work, what it changes in #59, #62 and #14, and its sources.

## How it was verified

- Each claim about Android, Windows, Spotify's terms and other apps was read at its source on
  2026-12-23; the file's table says what is verified, reported or inferred.
- Nothing was tried on a phone or on Windows. Step 3 of its order of work does that.

## What remains open

- The owner's answer on the core, and the file's three smaller questions. They are asked outside
  this repository.
- After a yes: an ADR, because the core adds a language and a way in for devices, and a revision of
  `docs/02-domain-model.md` §2 for matching YouTube by title and time.
- Its place in `docs/07-roadmap.md`; the file leans to M1.

## What carried it

Asking what a part needs from the outside before planning it: Spotify's new terms turned the plan's
largest choice round on the day it was written.
