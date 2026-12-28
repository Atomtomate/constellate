# Where things stand

*One page, overwritten: what is true now and is no change of its own. What was done is in the pull
requests (`git log`), what is planned in [07](07-roadmap.md), what is undecided in
[08](08-open-questions.md). A line that no longer holds is deleted, not marked.*

## Now

- **The system's shape** is [the general design](design/general.md): separate apps that cooperate
  over a broker ([ADR-0007](adr/0007-separate-apps-over-a-broker.md), accepted on 2026-12-27). How
  the exchange works is not designed yet, and nothing of the broker is built. ADR-0006's first
  slice, the skeleton of the core, is built ([07](07-roadmap.md)): the front door passes the
  core's health and refuses every other route, on the development machine until Q-E is answered.
- **The collection** ([07](07-roadmap.md), M2) becomes part of the knowledge base, an app of its own
  whose repository was made on 2026-12-27. It starts after the knowledge base's trial of an existing
  tool as the way in (the owner, 2026-12-27). Its form is the owner's to work out in a session of
  its own, and no screen is built before that. How its data is structured is Q-I in
  [08](08-open-questions.md), and is designed there; #74, an earlier proposal, is closed.
- **The log rests** ([07](07-roadmap.md), M1): no real file is imported into it.
- **Recording is closed**: #59, #62 and #64 were not merged, and their branches stay. The issues #11
  to #14 and #45 belong to it, and nobody works on them.

## To do, not urgent

- The projects' repositories carry the same check scripts as copies, about 650 lines each. One home
  for them is worth it the first time a fix has to go into all of them.
- ADR-0003 needs a dated revision for #60, which nobody has written: an offline play starts at the
  device's stamp, and a record whose identifier changed is known by its start and length.
- `api/src/constellate/main.py` sets `root_path`, which FastAPI calls deprecated.
- The first version of the collection needs an export and a backup of its own, in the knowledge
  base: the export in `api/` writes plays only.
- When Spotify's file arrives, around 2027-01-22, it is checked in a database that is thrown away
  (#15). What to look at is in `docs/handoffs/2026-12-23-m1-export-hardening.md`, "The first real
  import", and `docs/handoffs/2026-12-16-m1-lane-4a.md`, "What the real export must confirm".
- If the owner's PC has the nightly task `constellate-worktree-sweep`, it is deleted there, since
  the script it runs is gone: `schtasks /delete /tn constellate-worktree-sweep`.
- A push from the owner's PC is timed once, for #36.
- `scripts/hook_stop.py` does nothing. A session that started before 2026-12-25 may still call it
  at the end of every turn, and it goes once none of them is left.
- GitHub still takes the commits' messages for a squash commit, since a cloud session may not write
  the repository's settings. Until the owner sets "Pull request title and description" as the
  default there, whoever merges passes the pull request's title and text with the merge
  (`-f commit_title=... -F commit_message=@FILE`), as was done for #84.
- A PR's text changed in the same moment as it is marked ready can leave it green with nothing read:
  the run for the edit still sees a draft, and it cancels the run for the ready mark, as happened
  on #86. Whoever merges reads the last `record` run's line "pull request: ready", and re-runs the
  cancelled one where it says "a draft". A fix lets the check ask GitHub for the PR as it is now.
- `git commit -a` and `git commit <path>` run no check before the commit, because the hook then
  reads the old index (`.githooks/pre-commit`). The push hook and the build still run them all.

## Known and left

- A zip cut short by a broken download is read as JSON, and its failed run names no file.
- When writing down a failed run fails as well, `services/enrich.py` does not name the first
  failure.
- What YouTube answers for a removed video is not known. As an error it would stop the lengths
  command at that call every day (`docs/01-data-sources-youtube.md` §4). One call that asks for a
  removed video beside a live one would settle it.
- One play in about 60,000 can be missed where two files of one Spotify export meet
  (`docs/handoffs/2026-12-23-m1-export-hardening.md`).
- The retro of 2026-11-04 took effect in this repository only: its half in the fleet,
  `Atomtomate/agents#26`, was closed unmerged.
