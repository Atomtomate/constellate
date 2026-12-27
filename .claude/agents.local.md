# `agents.local.md` — this repository's answers to the generic fleet

The agents in `.claude/agents/` are a **generic fleet**, shared across repositories and
carrying no knowledge of this project (ADR-0001). This file is where that knowledge lives
instead: a generic definition reads `../agents.local.md` for anything specific to *this*
repo, so the fleet stays reusable and this repo keeps control of its own facts. It is a
sibling of the submodule (`.claude/agents/`) and of the per-agent memory
(`.claude/agent-memory/`, created when its first entry is earned), by one rule — knowledge
goes where its subject is.

Where a fact already has a home in this repo, this file **points at it** rather than
copying it; a rule stated twice is a rule that will eventually contradict itself. What is
stated here in full is what has no other home — the file-ownership map, the sessions and the
board numbers.

Where the project stands is [`docs/07-roadmap.md`](../docs/07-roadmap.md)'s and
[`docs/08-open-questions.md`](../docs/08-open-questions.md)'s to say (the owner, 2026-11-03). A
section below that says *not yet* stays so until the question it names is answered, and an agent
that finds one empty reports it, as its definition says, rather than inventing the answer.

## Modes

One mode: nobody will say continue, so a session does not end its turn with the review pass unrun.
Nothing holds it to that any more; the build only refuses a ready PR that was not reviewed. What
waits for the owner is the root `CLAUDE.md`'s working agreement.

| Size | When | Plan | Who builds |
|------|------|------|-----------|
| small | the fleet manual's **tiny** bar | a paragraph, with its size estimate and test-time budget | the specialist that owns the files, or the session where none does |
| large | everything else | `impl-director`'s, then each specialist's, with both budgets; `pr-review` reads the settled plan before code | the specialists, in the director's order |

A briefed lane answers to the coordinator, so it sends an owner-only question to the desk (below,
"Project docs and record"). One session carries one PR from its brief to ready, and ends;
its size limit is `autoCompactWindow` in `.claude/settings.json`.

## File ownership (the implementation specialists)

The map was decided by ADR-0002, and this is its only living copy. Since ADR-0006 (2026-12-25) it
covers the history-files service in `api/` and today's web client; the core's line follows the
table. The line between database and backend is SQL: `repos/` is the only module that knows it.
`<pkg>` is `api/src/constellate/`.

| Agent | Owns | Never touches |
|-------|------|---------------|
| `impl-database` | `<pkg>/models/`, `<pkg>/repos/`, `<pkg>/db.py`, `api/alembic/`, and their tests under `api/tests/` | routers, services, sources, the contract |
| `impl-backend` | `<pkg>/api/`, `<pkg>/services/`, `<pkg>/domain/`, `<pkg>/sources/`, `<pkg>/main.py`, `<pkg>/poll.py`, `api/openapi.json`, `api/scripts/`, and their tests under `api/tests/` | migrations, SQL |
| `impl-frontend` | `web/` | anything under `api/` |

**A module these rows do not name belongs to the agent whose layer imports it** — to the lower
one where both do, which is the direction the layering already runs — **and a module nothing
imports is an entry point, and `impl-backend`'s**, an importer run as a command included. The
rows name only the modules the scaffold starts with, so the next one added does not need this
table edited to have an owner. `config.py` and `api/pyproject.toml` are the exceptions the rule
does not decide, since every layer depends on them: a setting or a dependency belongs to whoever
is adding it — a migration's to `impl-database`, an endpoint's or a source's to `impl-backend`.

**A break in constructing a `models/` object in a test belongs to whoever changed the model.**
"Their tests under `api/tests/`" divides the suite but not its shared fixtures, which are built
from `models/` objects. `impl-database` fixes the construction — in a fixture or in a test
body, in whichever file it lives, the other agent's included — and nothing else in that file;
the assertions around it, and what the test is about, stay with the file's owner.

**`core/` is `impl-backend`'s**, the Kotlin core of ADR-0006, its contract `core/openapi.yaml`
included.

No specialist owns `infra/` — the stack in `infra/stack/`, its front door's Caddyfile, the
scheduled task's definition and its installer — which is edited from the session, nor the record:
`docs/`, `scripts/`, the `CLAUDE.md` files, this overlay.

## The contract, and the order

- The core's contract is `core/openapi.yaml`, which its tests validate the server against
  (`core.yml`); `core/CLAUDE.md` says how.
- The history-files service's contract is `api/openapi.json`: committed, and checked in CI
  twice — `api.yml` runs `python scripts/export_openapi.py --check` against the code, and
  `web.yml` runs
  `npm run check:api-types` against the client generated from it, one step further down. What
  it guarantees is the root [`CLAUDE.md`](../CLAUDE.md#standing-constraints)'s standing
  constraints; what its conventions mean — the envelope and the closed `ErrorCode`, cursor
  pagination, UTC times, `X-Request-ID` — is
  [`docs/03-architecture.md`](../docs/03-architecture.md)'s Conventions. The fleet's build
  order — schema, then API and contract, then clients — holds, and is the order the scaffold
  was built in.
- Regenerate after any change to the API surface: from `api/`, with its venv,
  `python scripts/export_openapi.py` (that is `api/scripts/export_openapi.py`; it refuses to
  export from a `constellate` package that is not this checkout's), then from `web/`,
  `npm run generate:api-types`, and commit both files with the change. The pre-push hook runs
  both checks when the change calls for them (`scripts/gates.py`). What a client leans on in
  the contract by name — the error schemas, the request-id header — is `web/CLAUDE.md`'s.

## Layers, architecture, and the standard

- The standard and its reasoning: [`docs/03-architecture.md`](../docs/03-architecture.md) —
  the layer order, where `sources/` and the entry points sit, the three seams, and the API's
  conventions.
- The per-layer rules in detail: `api/src/constellate/CLAUDE.md` — what belongs in which
  layer, the `SourceAdapter` seam, the entry points, the one sanctioned SQL, who configures
  logging.
- The layering check `pr-review` runs: `python scripts/check_layering.py` from the
  repository root, on a bare interpreter. It derives which modules outside the layers are
  leaves from what reaches them, sanctions the readiness probe's `select 1` by file and
  statement, and holds `sources/` to `docs/03`'s rule — its tests under `scripts/tests/` carry
  a case for each direction of it. `record.yml` and the hooks run it on every change.
- The web client's own layer rule is `web/CLAUDE.md`'s, enforced by `web/src/layering.test.ts`
  at `npm test` from `web/`.

## Project docs and record

Where the written direction lives, for the agents that read it — chiefly `impl-director`
and `pr-review`:

- Vision and scope, with the out-of-scope table:
  [`docs/00-vision-and-scope.md`](../docs/00-vision-and-scope.md).
- Roadmap and milestones — what each contains and what is deferred:
  [`docs/07-roadmap.md`](../docs/07-roadmap.md), which the desk's plan shows.
- Open questions not yet decided: [`docs/08-open-questions.md`](../docs/08-open-questions.md).
- Decisions: [`docs/adr/`](../docs/adr/), each with a Status (Accepted / Proposed /
  Superseded / Parked).
- Parked research, off the roadmap and not to influence a design decision until unparked:
  [`docs/investigations/`](../docs/investigations/).
- The domain model: [`docs/02-domain-model.md`](../docs/02-domain-model.md).
- What is in flight: the open PRs, whose texts say it, and
  [`docs/where-things-stand.md`](../docs/where-things-stand.md), which every session sees at start.

**The desk** is the session named under "Sessions" below; its page is private, so no link stands
here (the owner, 2026-12-23). A question for the owner goes to it with `send_message`: what
it is about, what waits for the answer, what each choice brings and costs, and a recommendation. A
session that cannot send one files the question as an issue with a leaning, without anything
private, and the coordinator takes it there. Only an approval a session has to be given in its own
chat is asked in that chat.

**Work on the agent setup itself** — this overlay, a `CLAUDE.md`, `scripts/` — has its direction in
ADR-0001 and on the agents board below, as `pr-review` reads it. What the agents themselves need
changed, a definition or the desk's template, is asked of the agents' coordinator ("Sessions" below;
the owner, 2026-12-24 and 2026-12-25), never made here: with `send_message`, or as an issue here
labelled `agents` where a session cannot send one, which the coordinator takes there. That is edited
in the fleet's repository. What is edited here, this overlay and `scripts/review_briefs.py` among
it, stays a PR here, which that session may be asked to draft.

**One text per change** (ADR-0001, revised 2026-12-23). A friction note stays what the definitions
say, a file in `docs/friction/`, whose README says what one holds. Where a definition of the fleet
names another file or script, it means here:

| A definition says | Here |
|---|---|
| a handoff, its "What remains open" | sections of the PR's text; what outlives the PR goes on `docs/where-things-stand.md` or becomes an issue |
| a review report in `docs/reviews/` | `.work/review.md`, which git ignores; what it found goes into the PR's text |
| a plan in `docs/reviews/` | that place and name, committed, when more than one session builds from it; else a file in `.work/` |
| `open_work.py` | `git log origin/main`, whose messages are the PRs' texts from 2026-12-24 on, and `gh api` for the open ones |
| `worktree_status.py`, `close_report.py`, `check_board.py` | nothing; `git status` before the turn ends, and `scripts/remove_worktree.py` for a finished worktree |
| "nothing the PR, the handoff or a report already says", of a PR's text | that holds for what the owner is told; the PR's text is the record, and says it once |

## Sessions

Names only: ids, links and anything private stay out of this public repository.

- Coordinator: "Project overview: coordinator", a cloud session, in place of "Constellate
  coordinator" (the owner, 2026-12-27)
- The agents' coordinator, for changes to the agents: "Coordinator Agents" (2026-12-25)
- Desk: "Constellate: desk"; its page: "Constellate desk" (2026-12-27)
- Standing reviewer: none (2026-12-25)
- Boards: "Constellate" and "Constellate agents", as "The boards" below says (2026-12-25)
- Scheduled tasks: none (2026-12-25)
- Pre-approved kinds of change: none (2026-12-25)
- Busy mode: off (2026-12-25)
- Facts and permissions the owner gave: the dated decisions in the root `CLAUDE.md` (2026-12-25)

## Review reports

`pr-review` is briefed by `python scripts/review_briefs.py`'s output, never freehand; the caller
puts the plan's size estimate and test-time budget in `--known`. It writes to `.work/review.md`. The
caller puts the commit, the `Reviewer:` line, the verdict, each finding in a line and what was done
about it under **Review** in the PR's text (root `CLAUDE.md`, "Working agreement"). The script
briefs a diff only: for a plan, the prompt names the plan's file.

## Domain invariants the reviewer enforces

`pr-review` holds a change to the root [`CLAUDE.md`](../CLAUDE.md#standing-constraints)'s
standing constraints, to [`docs/00-vision-and-scope.md`](../docs/00-vision-and-scope.md)'s
scope and non-goals, and to the checklist below. The checklist is a derived copy, condensed
from the documents each line names; they own the rules, and a change to one updates its line
here in the same PR.

- **One event per play.** Totals and the timeline read events. An event's item, start,
  duration and basis are resolved from its observations by precedence, never written
  directly. Its `service`, from the draft's source, and its `owner_id` are not resolved: set when
  the event is created, and never changed. The event carries no source, and its item may be null
  (ADR-0003, its revision of 2026-11-03; `docs/02-domain-model.md` §1).
- **Observations are immutable**, and deleted only with the ingest run that brought them or
  where their source's terms require it (ADR-0003, its Decision; `docs/02-domain-model.md`
  §4).
- **A record delivered again is dropped by its `record_key`**, the upstream record's identity,
  never the path's (ADR-0003). One whose key changed because an identifier came or went is dropped
  by its stream, start and duration (`docs/02-domain-model.md` §2).
- **A source's cursor commits in the same transaction as the observations it covers**, and
  drafts are stored oldest first (ADR-0003; `docs/02-domain-model.md` §2).
- **The root's two constraints from ADR-0003** — no catalogue data in the log, no item merged
  across services — bind as it states them; within a service, a merge rests only on an
  identifier the service gives, a Spotify ISRC (`docs/02-domain-model.md` §3).
- **Nothing depends on the cache.** No event's existence, start, measured duration, item or
  creator depends on a cache row; emptying the cache costs precision, never a play
  (`docs/02-domain-model.md` §4).
- **Retention follows each service's terms as `docs/02-domain-model.md` §4 sets them**: the
  cache's refresh-or-delete window, and how long a backup that holds cache rows may live. That
  section owns the numbers, and a change is checked against it.

## Anti-patterns of this project

Kept by this project's own sessions from their reviews' **Ledger** lines, in the shape of
`.claude/agents/review/anti-patterns.md`.

None yet. Two wait on a second sighting, both named in #90's text: "Open question cited as settled"
and "Changed after the yes".

## The boards

- **Product work** → GitHub **project 7** ("Constellate"), with a roadmap milestone.
- **Agent-setup work** → GitHub **project 8** ("Constellate agents"), label `agents`, no
  milestone.

`gh` is on PATH on the dev machine (root
[`CLAUDE.md`](../CLAUDE.md#environment-gotchas)); the commands that drive both boards
are `scripts/README.md`'s "The boards".

## Toolchain

- The checks under `scripts/` run on a bare Python 3.13, and their commands are
  `scripts/README.md`'s.
- `python infra/ready.py` makes a new worktree ready: the hooks, the fleet, `api/.venv` and
  `web/node_modules`, one of each per worktree (`infra/README.md`).
- The API's commands — tests, lint, the contract export — are `api/CLAUDE.md`'s "Running it".
- The web client's commands are `web/README.md`'s.
- `scripts/gates.py` runs whichever of these the change calls for from the hooks, and a
  toolchain that is not installed in the worktree is a skip it reports, never a failure.

## The running stack (for `ops`)

**There is no rig.** Nothing is deployed, `infra/stack.py` does not exist, and the three facts
the `ops` definition reads back from here — the main checkout to run stack commands from, the
rig's milestone, the test login — have no values. `ops` has nothing to operate until Q-E is
answered and its host runs a first service; invoked before then it should say so and stop.

- **Main checkout** — `C:\Users\Atomt\Documents\favorites_tracker`, for when there is
  something to run from it. The rig's milestone and the test login: none yet.
