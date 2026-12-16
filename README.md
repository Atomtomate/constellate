# Constellate

> On `main` today: importers for Spotify's extended history and YouTube's Takeout, and behind
> sign-in a timeline, totals and the sources' status; the whole log exports to one file. No real
> export has been imported yet. The [roadmap](docs/07-roadmap.md) says what is done and what is not.

A log of what the owner listens to on Spotify and watches on YouTube — when, and for how
long — and, on top of it, an atlas of favourite videos, music and websites and of the
thematic constellations between their creators. It exists to answer two questions with a
link instead of from memory: *what would you recommend?* and *who were those creators
again?*

**Created:** 2026-09-23

## Read in this order

| # | Document | What it answers |
|---|----------|-----------------|
| 00 | [Vision & Scope](docs/00-vision-and-scope.md) | The brief, what we build, what we do not |
| 07 | [Roadmap](docs/07-roadmap.md) | Milestones and what blocks what |
| 08 | [Open Questions](docs/08-open-questions.md) | What is still undecided |

[docs/adr/](docs/adr/) holds the decisions. [docs/investigations/](docs/investigations/)
holds parked research.

## First run

Needs Docker, Python 3.13 and Node 24. Written for Windows; elsewhere `py -3.13` is `python3.13`
and the venv's programs are in `.venv/bin/`. If a Postgres already runs on port 5432, skip the first
line and follow `infra/README.md`. The last two print what `api/.env` wants; make the id only once.

```
docker compose up -d --wait
cd api
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/alembic upgrade head
.venv/Scripts/python -c "import uuid; print(uuid.uuid4())"
.venv/Scripts/python -m constellate.sessions hash-password
```

```
CONSTELLATE_OWNER_ID=<the id>
CONSTELLATE_PASSWORD_HASH=<the hash>
CONSTELLATE_COOKIE_SECURE=false
```

Start the API from `api/` with `.venv/Scripts/uvicorn constellate.main:app`. In a second shell, from
`web/`, run `npm install`, then `npm run dev`, and sign in at http://localhost:5173.

## How work happens here

A shared fleet of Claude Code agents, mounted at `.claude/agents/` and told about this
project by `.claude/agents.local.md`
([ADR-0001](docs/adr/0001-adopt-the-shared-agent-fleet.md)). Every PR gets one review pass, by
`pr-review`; every task ends with a handoff; the closing step keeps the record and the two GitHub
boards in step, and `scripts/` says when they are not. The rules are in
[`CLAUDE.md`](CLAUDE.md).

After cloning:

```
git submodule update --init .claude/agents
git config core.hooksPath .githooks
git config extensions.worktreeConfig true
```
