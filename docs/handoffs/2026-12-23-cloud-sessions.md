# Build sessions can run on cloud machines
**Summary:** When a session starts on a cloud machine of Claude Code, `infra/cloud_start.py` makes the checkout ready and says what differs from the PC; on the PC it does nothing.
**State:** Open — the PR is finished and waits for the owner, because it changes `.claude/settings.json` and two `CLAUDE.md` files.

## What was done

A start hook of its own for cloud machines, `uv` as the source of Python 3.13 where that is missing,
a fleet address that works without an SSH key, and a CI job that starts a session this way on
Ubuntu. `infra/README.md`, "Build sessions in the cloud", says how it fits together; the PR body has
the rest.

The first version had a setup script for the owner to put into the cloud environment. It went: the
environment `Constellate` existed by then, with plain `python` and full network access, so nothing
has to be installed before Claude starts.

## How it was verified

- On a real cloud machine, by the coordinator there, on a fresh clone of `4d2c50a` with the fleet's
  repository attached: ready in 11 s. API tests on SQLite 452 passed, on Postgres 454 passed; web
  tests 112 passed; the web build and the record scripts' tests passed.
- The same run found two defects, both mended since: Docker's init script fails there, and the
  fleet is out of reach until its repository is attached.
- CI on Ubuntu 24.04 without Python 3.13: git hooks, API environment and web packages in 14 s.
- On the PC a real session started on this branch ran both start hooks without a fault; the new one
  printed nothing and takes about half a second while the PC is busy.
- Not run: a cloud session that starts with this branch's settings. `main`'s start hook did fire in
  one, and its stop hook too, after the fleet was attached.

## What remains open

- The first build session in the cloud shows whether the new start hook fires there and whether its
  note is enough to get from the start to a draft pull request with a review pass.
- Whether hooks still run when a session with the fleet attached is taken up again on a new machine.
