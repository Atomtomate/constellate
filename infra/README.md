# `infra/` — what runs the stack

What is here now:

- `ready.py` — makes a checkout ready to work in, below.
- `cloud_start.py` — what a cloud session runs first, below.
- `stack/` — what runs on the server (ADR-0006): `compose.yaml` starts the front door and a
  container per service, today the core; `Caddyfile` is the front door, which until sign-in passes
  only `GET /core/health` to the core; `check.sh` asks that from outside. `docker compose -f infra/stack/compose.yaml up -d --build` from the repository root starts
  it on 127.0.0.1:8080. Its public name and TLS arrive with Q-E's answer.
- `postgres/init-constellate.sql` — creates the `constellate` database and the role that owns
  it on the Postgres that `compose.yaml` at the repository root describes. That file says how
  one server on port 5432 is shared with the sibling project; this one says how the database
  gets onto it.

The serving rig follows Q-E (`docs/08-open-questions.md`), whose store half is answered: the stack
script, the Caddyfile, the scheduled task's definition and its installer arrive with the PR that
brings that host up, and ADR-0002's Consequences say they belong here when they do. Until then
`infra.yml` checks `compose.yaml` and the two commands, and the hooks run the commands' tests
(`scripts/gates.py`); the Caddyfile-validate and stack-script checks the ADR's appendix names
arrive with that same PR. No specialist owns this directory; it is edited from the session
(`.claude/agents.local.md`).

## Making a checkout ready

```
python infra/ready.py          # git hooks, agent fleet, api/.venv, web/node_modules
python infra/ready.py api      # only the parts named: hooks, fleet, api, web
```

Run it in a new worktree or a new clone, on Windows or Linux, with any recent `python`; the API's
environment is made with Python 3.13, which has to be installed unless `uv` is there to fetch it.
Run it again after a pull: it moves the fleet to the commit the checkout records, and installs only
what `api/pyproject.toml` or `web/package-lock.json` asks for anew.

## Build sessions in the cloud

A build session can run on a cloud machine of Claude Code instead of the PC, and goes on while the
PC is off. It runs in the environment `Constellate`, which needs no setup script and holds no key
and no data: whenever a session starts, `cloud_start.py` runs `ready.py` and says what differs from
the PC.

- **One repository.** Start it with this repository alone, outside a claude.ai project. A session
  that starts with a second one, even the fleet's, runs no hook of `.claude/settings.json`: nothing
  is set up, and it is not shown where things stand. Another session starts one with the tool
  `create_session`: `source_url` is this repository, and there is no `environment_id` when the
  caller runs in `Constellate` itself.
- **The fleet** is private, and a cloud machine reads only the repositories attached to its session.
  So the session attaches it after the start and runs `python infra/ready.py fleet`; its hooks go on
  running. Whether they still do once it is taken up again on a new machine is not known. The
  address is the one beside this repository's own (`.gitmodules`): a cloud machine has no SSH key.

## Creating the database

On an empty volume nothing is needed: `docker compose up -d` from the repository root starts
Postgres, and the image's entrypoint runs the script once, at first start. On a server that
already holds data — the sibling's `boardgame-tracker-db-1` on the dev PC, or this one after
its first start — run the same file by hand, once, as that container's superuser (its
`POSTGRES_USER`: `bgtracker` in the sibling's, `postgres` here):

```sh
docker exec -i boardgame-tracker-db-1 psql -v ON_ERROR_STOP=1 -U bgtracker -d postgres \
  < infra/postgres/init-constellate.sql
```

PowerShell has no `<`: pipe the file in instead, `Get-Content -Raw <file> | docker exec -i …`.
In this project's own container the file is already mounted, so no redirection is needed:
`docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d postgres -f
/docker-entrypoint-initdb.d/10-constellate.sql`. The script is idempotent, so running it against
a server that already has both is harmless. What it fixes — role `constellate`, password
`constellate`, database `constellate`, on `127.0.0.1:5432` — is what `config.py`'s default URL
names, so a fresh checkout reaches the database with no setting set.
