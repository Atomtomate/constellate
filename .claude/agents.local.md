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
stated here in full is what has no other home — the file-ownership map and the board
numbers.

Where the project stands is [`docs/07-roadmap.md`](../docs/07-roadmap.md)'s and
[`docs/08-open-questions.md`](../docs/08-open-questions.md)'s to say (the owner, 2026-11-03). A
section below that says *not yet* stays so until the question it names is answered, and an agent
that finds one empty reports it, as its definition says, rather than inventing the answer.

## Modes

| Mode | Declared by | What it expects of the session |
|------|-------------|--------------------------------|
| unattended | nothing; the default (the fleet manual records the owner's decision of 2026-09-14) | Nobody will say continue: the turn does not end with the review pass unrun, and `scripts/hook_stop.py` enforces it. |
| attended | `git config --worktree constellate.mode attended` in the owner's own checkout (this clone has `extensions.worktreeConfig` on) | The owner is in the loop: the hook asks for the pass once a PR is open, not before. |

`scripts/mode.py` reads the key for both hooks; anything but `attended` is unattended. What waits
for the owner in either mode is the root `CLAUDE.md`'s working agreement.

| Size | When | Plan | Who builds |
|------|------|------|-----------|
| small | the fleet manual's **tiny** bar | a paragraph, with its size estimate and test-time budget | the specialist that owns the files, or the session where none does |
| large | everything else | `impl-director`'s, then each specialist's, with both budgets; `pr-review` reads the settled plan before code | the specialists, in the director's order |

A briefed lane answers to the coordinator, so in any mode it sends an owner-only question to
the desk (below, "Project docs and record"). One session carries one PR from its brief to
ready, and ends.

## File ownership (the implementation specialists)

The map was decided by ADR-0002, and this is its only living copy. The line between database and
backend is SQL: `repos/` is the only module that knows it. `<pkg>` is `api/src/constellate/`.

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

No specialist owns `infra/` — the stack script, the Caddyfile, the scheduled task's definition
and its installer — which is edited from the session, nor the record: `docs/`, `scripts/`, the
`CLAUDE.md` files, this overlay.

## The contract, and the order

- The contract is `api/openapi.json`: committed, and checked in CI twice — `api.yml` runs
  `python scripts/export_openapi.py --check` against the code, and `web.yml` runs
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
  a case for each direction of it. `record.yml` and the pre-commit hook run it on every change
  under `api/`.
- The web client's own layer rule is `web/CLAUDE.md`'s, enforced by `web/src/layering.test.ts`
  at `npm test` from `web/`.

## Project docs and record

Where the written direction lives, for the agents that read it — chiefly `impl-director`
and `pr-review`:

- Vision and scope, with the out-of-scope table:
  [`docs/00-vision-and-scope.md`](../docs/00-vision-and-scope.md).
- Roadmap and milestones — what each contains and what is deferred:
  [`docs/07-roadmap.md`](../docs/07-roadmap.md).
- Open questions not yet decided: [`docs/08-open-questions.md`](../docs/08-open-questions.md).
- Decisions: [`docs/adr/`](../docs/adr/), each with a Status (Accepted / Proposed /
  Superseded / Parked).
- Parked research, off the roadmap and not to influence a design decision until unparked:
  [`docs/investigations/`](../docs/investigations/).
- The domain model: [`docs/02-domain-model.md`](../docs/02-domain-model.md).
- What is in flight — open PRs with the record files they carry, handoff items still open,
  friction notes unprocessed: `python scripts/open_work.py --fetch`
  ([`scripts/README.md`](../scripts/README.md)). The director reads it for what shares the
  request's files or issues; every session sees it at start through the hook there.

**The desk** is the session "Julians Desk" in the owner's account; its page is private, so no link
stands here (the owner, 2026-12-23). A question for the owner goes to it with `send_message`: what
it is about, what waits for the answer, what each choice brings and costs, and a recommendation. A
session that cannot send one files the question as an issue with a leaning, without anything
private, and the coordinator takes it there. Only an approval a session has to be given in its own
chat is asked in that chat.

**Work on the agent setup itself** — this overlay, a `CLAUDE.md`, `scripts/` — has its
direction in ADR-0001 and on the agents board below, as `pr-review` reads it.

The friction and handoff channels (`docs/friction/`, `docs/handoffs/`) are the fleet's own
conventions; the fleet `CLAUDE.md` states them, and each directory's README states its
header contract.

**Record index.** The index of either directory is derived, not stored —
[`docs/handoffs/README.md`](../docs/handoffs/README.md) and
[`docs/friction/README.md`](../docs/friction/README.md) state each one's contract; this
overlay owns only who writes which line. The closing step writes a handoff's header and
edits no table; folding one rewrites its own `**State:**` to `Folded YYYY-MM-DD — …` naming
where its content and open items went. The retro processing a friction note rewrites that
note's own `**Retro:**` line — and so does a session that acts on a note at the owner's
direction. `python scripts/record_index.py [handoffs|friction|all] [--open]` prints the
index on demand.

## Review reports

`pr-review` is briefed by `python scripts/review_briefs.py`'s output, never freehand; the
caller puts the plan's size estimate and test-time budget in `--known`. Its one report is
`docs/reviews/<branch>/pr-review.md`, `<branch>` being the branch name with a leading
`claude/` dropped, committed after the fold or with it, never before; the implementation
agents' plans sit beside it as `<agent>.md`, files in backticks and never links. A first report
is renamed `pr-review-first-pass.md` before an earned second pass runs. The script briefs a
diff only: for a plan, the prompt names the plan's file, and the report is `pr-review-plan.md`.
"Open the PR" in a brief is `gh pr create --draft`.

**The retro's ledger.** `python scripts/failure_ledger.py` prints, since the last retro
handoff, the half of `retro.md`'s "Read first" list that this repo's files and git hold. A
retro's predictions are a numbered list under a heading named exactly `Predictions`, and a
review report's verdict line and `### N.` headings are what the script reads from it.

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

None yet; `pr-review` proposes and the `retro` folds, in the fleet ledger's shape.

## The boards

- **Product work** → GitHub **project 7** ("Constellate"), with a roadmap milestone.
- **Agent-setup work** → GitHub **project 8** ("Constellate agents"), label `agents`, no
  milestone.

`check_board.py` enforces the split. `gh` is on PATH on the dev machine (root
[`CLAUDE.md`](../CLAUDE.md#environment-gotchas)); the closing-step board rules are the
fleet's to state, and the commands that drive both boards are `scripts/README.md`'s
"Driving the boards".

## Toolchain

- The record scripts under `scripts/` run on a bare Python 3.13, and their commands are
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
