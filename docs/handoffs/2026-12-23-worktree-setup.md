# One command makes a checkout ready to work in
**Summary:** `python infra/ready.py` switches the git hooks on, brings the agent fleet to the recorded commit, makes `api/.venv` and installs `web/node_modules`; a repeat run takes seconds.
**State:** Folded 2026-12-23 — merged as #61; the texts it left open are in the PR of `2026-12-23-cloud-sessions.md`.

## What was done

`infra/ready.py`, standard library only, with tests and a CI step that runs it on a clean Linux
checkout. `README.md` and `infra/README.md` name it. The PR body has the rest.

## How it was verified

- A new worktree on the fully loaded PC: 77 s. A repeat run: 2.5 s. A clean CI machine: 15 s.
- In that worktree afterwards the API suite, the web tests and the web build passed.
- Three broken states, made on purpose in a throwaway worktree, were repaired by one run: a fleet at
  an older commit, a dead hooks path in the worktree's own git config, an environment without pip.

## What remains open

- An environment made with an older Python fails, with its reason, once `requires-python` rises; delete
  `api/.venv` then.
- The root `CLAUDE.md`, `api/CLAUDE.md` and `web/README.md` still describe the by-hand steps. Their
  new text is on `claude/cloud-sessions`, which the owner sees before it merges.
