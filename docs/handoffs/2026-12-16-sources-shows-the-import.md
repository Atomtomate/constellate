# Sources shows every file of an import, and a first run from the README
**Summary:** `/sources` lists each source's recent runs, `hash-password` reads a pipe, and the README takes a clone to a signed-in screen.
**State:** Open — PR #52 is ready and waits for the coordinator's merge.

## What was done

PR #52's body has the delivery and the review's dispositions. What the next lanes meet:

- An import is a run per file, and the contract names neither the import nor the file. The screen
  lists runs; only the row says that a file in the middle failed, since the card follows the last run.
- `RECENT_RUNS` is 30. An export of more files than that loses its first ones from the screen.
- A piped password holding a `?` or an outer space is refused: Windows shells put them there.

## How it was verified

360 API tests on SQLite and 112 web tests. The README was followed in a fresh clone in PowerShell on
compose's Postgres, through sign-in, with a three-file and a fifteen-file made-up import, in a real
browser. Its branch for a Postgres already on port 5432 was not run. The review's fold is covered by
tests; the failed row's mark was also seen on a static page with the real stylesheet.
