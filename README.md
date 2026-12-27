# Constellate

> On `main` today: importers for Spotify's extended history and YouTube's Takeout, and behind
> sign-in a timeline, totals and the sources' status; everything exports to one file. Since
> 2026-12-27 the system is a set of separate apps that cooperate over a broker, each in a
> repository of its own ([the design](docs/design/README.md)). The collection is not built. The
> [roadmap](docs/07-roadmap.md) says what is done and what is not.

A collection of the videos, music, creators and websites its owner chose, with their own reviews
and notes, and of the thematic constellations between them. The history files of Spotify and
YouTube are read to choose from, and later for patterns; nothing records what is played. It exists
to answer two questions with a link instead of from memory: *what would you recommend?* and *who
were those creators again?*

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

Needs Docker, Python 3.13 and Node 24. Written for Windows; elsewhere the venv's programs are in
`.venv/bin/`. If a Postgres already runs on port 5432, skip the first line and follow
`infra/README.md`. The last two print what `api/.env` wants; make the id only once.

```
docker compose up -d --wait
python infra/ready.py api web
cd api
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
`web/`, run `npm run dev`, and sign in at http://localhost:5173.

## How work happens here

A shared fleet of Claude Code agents, mounted at `.claude/agents/` and told about this
project by `.claude/agents.local.md`
([ADR-0001](docs/adr/0001-adopt-the-shared-agent-fleet.md)). Every PR gets one review pass, by
`pr-review`, and its text is the only one a change has. What is no change stands in
[`docs/where-things-stand.md`](docs/where-things-stand.md). The rules are in
[`CLAUDE.md`](CLAUDE.md).

After cloning, and in every new worktree, `python infra/ready.py` switches the git hooks on, fetches
the agent fleet and installs what the checks need.
