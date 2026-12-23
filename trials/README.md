# Trials of the import and of the live sources

This folder is on a branch that is never merged. It holds the scripts the backend coordinator used to
check #57 to #64 against invented listening, so that a session on another machine can go on with
them. Nothing in it is real: every song, name and date is made up.

Run each from the `api/` of the checkout to test, with that checkout's venv and
`PYTHONPATH=<that api folder>/src`. A work folder is emptied first, so give one of its own.

| Script | What it answers | Seconds |
|---|---|---|
| `trial_import.py <spotify-SEED, de or en> <api> <work>` | Is every play of an invented export in the log once, with its time and name, after a second import and after a longer export written another way? | 55 |
| `loops.py <api> <work> <seed>` | Does a song looped offline survive that one of its rows gains or loses its identifier? `LOOPS=400` halves the time. | 75 |
| `split_loops.py <api> <work> <seed> [case ...]` | Does such a song survive that the export's files cut it in two, that two exports lie in one folder, that files are given singly? | 30 |
| `compare_live_export.py <api> <work> <seed 1-3> [case ...]` | Which live plays are counted twice or lost once the export arrives? | 15 a case |
| `pause_limit.py` | What does each limit on a pause cost? | 10 |
| `trial_sampler.py <api> <work> <seed> [days]` | Does the sampler of #59 count listening time correctly? | 15 for 20 days |
| `compare_export.py <zip, folder or file> ...` | Does the log hold what a real export holds? It prints counts only, never content, and works on the owner's files too. | 5 |

`live-plays.patch` is the prototype of the rule in #62's description, to be applied on #60. The tests
of the pairing it takes out fail with it and go with that code.

`split-loops.patch` is a form of #60's importer that was tried and not built, to be applied on `6adc89e`.
It has no tests. "Left" in #60's description says what it cures and what it breaks: with two exports in
one folder it can store offline plays twice.

`case-1` to `case-3` are the three histories `compare_live_export.py` and `pause_limit.py` read: what
was played, what the sampler saw of it and what Last.fm scrobbled.
