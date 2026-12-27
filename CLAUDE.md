# Constellate

A collection of the videos, music, creators and websites its owner chose, with their own reviews
and notes, and of the thematic constellations between their creators, so that "what would you
recommend?" and "who were those creators again?" are answered with a link rather than from memory.
The history files of Spotify and YouTube are read to choose from, and later for patterns; nothing
records what is played. The brief, and everything derived from it, is
[`docs/00-vision-and-scope.md`](docs/00-vision-and-scope.md).

Where the project stands is not restated here: [`docs/07-roadmap.md`](docs/07-roadmap.md)'s done
markers say what is built, and [`docs/08-open-questions.md`](docs/08-open-questions.md) says what
is still open (the owner, 2026-11-03, chose "Drop the banners (Recommended)";
`docs/handoffs/2026-11-03-m1-record-step.md` quotes the ask).

## Working agreement

The owner wants control over what happens.

- **Ask before major implementation decisions.** Anything that would be expensive to
  reverse, settles an open question in `docs/08-open-questions.md`, or contradicts an ADR.
  Offer a recommendation with it — a question without a leaning is just work handed back. In an
  instruction file, a technical fact may follow the code without a question; what changes a rule,
  the project's aim or what a session may do goes to the owner first (their decision, 2026-12-23).
- **Feature branch per task, PR at the end of it.** Never commit to `main`.
- **A PR opens as a draft and stays one until it is ready to merge**; who then merges it, and on
  whose yes, is the coordinator's rule below. **Its text is the only text of the change**, and
  becomes the message of the squash commit on `main`, which is the one way a PR is merged: what was
  done and why, how it was checked, a **Review** section, a **Measured** section with the lines
  added and each touched suite's wall time beside the plan's budgets, what fought back on the way,
  the review's **Ledger** lines, and what is left open.
- **Ready means** that CI is green, that the PR goes into `main` and waits on no other, and that its
  text is complete. Its Review section opens "Reviewed at `<commit>`", or "Reviewed at `<commit>`,
  folded at `<commit>`" where findings were fixed, which is all the build reads of it, and says what
  was found, what was done about it and what was dismissed, with reasons. A PR with no behaviour or
  decision content may say "Not run: <why>" there instead. The build accepts that only where nothing
  but documents and the fleet's pointer changed, since the owner decided on 2026-12-24 that a change
  to the project's own checks always gets a review, as the product does. The build refuses a ready
  PR whose Review section lacks this, whose code changed after the commit it names, or that goes
  elsewhere or waits (`scripts/check_pr.py`); whether the rest of the text is there, whoever merges
  looks. A draft passes that check on the same commit, so merge only once the run that the ready
  flag starts is green.
- A PR that stacks on another is based on that branch, says "merge after #N", carries the
  `reviewable` label once its own gates are met, and stays a draft until its base has merged; GitHub
  then retargets it to `main`. One that waits on a PR in another repository says "merge after
  `owner/repo#N`" and stays a draft the same way. One that is finished and still cannot go ready
  says `Blocked: <reason>`, on a line of its own.
- **`main` is protected** since 2026-11-03 (the owner chose "Protect as leaned (Recommended)";
  `docs/handoffs/2026-11-03-m1-record-step.md` quotes the ask): the `record` check is required of
  every merge, administrators included (the owner, 2026-11-04: "Yes, bind administrators"), with no
  force-pushes, no deletions and no required reviews.
- **Work starts from a row the owner approved on the desk's plan, and what the coordinator may merge
  without asking is small.** Both rules are
  [`coordinator.md`](.claude/agents/coordinator/coordinator.md)'s, "The plan" and "Merging" (the
  owner, 2026-12-25, chose "Adopt all"; it replaces the merge rule they chose on 2026-10-19). The
  coordinator is the session planning for the owner, which briefs the lanes; a briefed lane merges
  nothing. Questions for the owner go to the desk, as the overlay says; a trivial one gets the
  recommended option after the wait it states (the owner, 2026-10-19), never a row of the plan and
  never a merge.
- Keep commits logically ordered so `git log -p` reads in sequence.

### Who this session talks to

Two agents are entry points from here. Each owns the choosing below it, so this session
does not route work itself:

- **`impl-director`** — implementation work by default, including work inside a single
  layer. It plans across the layers, says what each owns and in what order, and hands off;
  it writes no code. It cuts along the file-ownership map in `.claude/agents.local.md`
  (ADR-0002).
- **`ops`** — the running stack, not the repository; whether there is one yet to operate is
  the overlay's to say, and `ops` invoked before there is stops.

Whether the agents work well is judged once a week by the fleet's
[agent review](.claude/agents/review/agent-review.md), a session the agents' coordinator starts.
How a change to the agents is asked for is the overlay's to say, under "Project docs and record".

Invoke them by name, and write a prompt that stands alone — every agent starts cold. The
rest are reachable but not a menu this session chooses from: the implementation
specialists (`impl-database`, `impl-backend`, `impl-frontend`) are briefed by the director,
or directly **only when the owner asks for that agent by name**, and write by the rules under
[Style](#style); `qa` walks the product against a stated goal, after a milestone or when the owner
asks and never per PR; `pr-review` runs once on every PR. Their scopes, models and how to brief
one are in the fleet's [`.claude/agents/CLAUDE.md`](.claude/agents/CLAUDE.md); this
project's answers to the generic fleet are in
[`.claude/agents.local.md`](.claude/agents.local.md), the overlay (ADR-0001).

### The standard pre-review pass

**Run `pr-review` once on every PR when its code is done — before the turn that reports it,
not when asked — and act on what it finds.**
A second pass runs only when a fix changed code non-trivially, over that fix's range
(`--since`). A weight finding blocks like a defect. The brief is
`python scripts/review_briefs.py`'s output, never freehand.

**Verify before acting** — the fleet manual's "Using them" says what that means, for a
reviewer's claim and for one read in a handoff or an issue.

Fix what is real, then tell the owner what was found **and what was dismissed, with
reasons** — including findings you disagreed with. Never quietly bury one. The follow-ups
a reviewer recommends outside its scope get the same treatment: done, filed, or declined
with a reason.

### Finishing

A task ends with its PR's text. What it leaves behind that is no change goes on
[`docs/where-things-stand.md`](docs/where-things-stand.md), one page that is overwritten, or
becomes an issue on one of the two GitHub boards — product work, and the agent setup. Where the
fleet's manual names handoffs, the overlay says what takes their place.

## Where things are

| Path | What |
|------|------|
| `docs/adr/` | Decisions. Check status: Accepted, Proposed, Superseded or Parked. |
| `docs/design/` | What every project of Constellate shares: the general design, a page per part, the list of projects, and how a change reaches them. Start with its `README.md`. |
| `docs/00`, `02`, `03`, `07`, `08` | Scope, domain model, architecture, roadmap, open questions. |
| `docs/ideas/` | Idea capture: one file per idea, developed later or never. Has its own `CLAUDE.md`; read it before filing one. |
| `docs/investigations/` | **Parked** research. Nothing here influences a design decision until deliberately unparked. |
| `docs/where-things-stand.md` | What is true now and is no change: what waits, what is known and left. One page, overwritten. |
| `docs/digests/` | Closed on 2026-12-25, with the `manager` that wrote them. Kept to be read, never added to. |
| `docs/reviews/` | The plans that more than one session builds from. The review reports in it are old. |
| `docs/friction/` | One note per time an agent's process failed it. Written by the agent, read by the weekly agent review. |
| `docs/handoffs/` | Closed on 2026-12-23. Kept to be read, never added to. |
| `api/` | The history-files service, package `constellate`: FastAPI, SQLAlchemy and Alembic on Postgres (ADR-0002, kept as one service by ADR-0006) — the layers, the migrations, the tests, and `api/openapi.json`, its contract. See `api/CLAUDE.md`. |
| `core/` | The core program's skeleton: Kotlin, Ktor and Gradle (ADR-0006; whether a core remains is open, ADR-0007), served under `/core`, with `core/openapi.yaml`, its contract, checked against it by its tests. See `core/CLAUDE.md`. |
| `web/` | Today's web client: React + Vite, TypeScript, a consumer of the client generated from the contract. It grows no further (ADR-0006, point 13). See `web/README.md` and `web/CLAUDE.md`. |
| `compose.yaml` | The development Postgres: one server on `127.0.0.1:5432` shared with the sibling project, this project's database and role on it. The API runs on the host. |
| `infra/` | What runs the stack, and what makes a machine ready to build on: `python infra/ready.py` for a new worktree or clone, which a cloud session runs by itself. `infra/stack/` is what runs on the server: the front door and a container per service (ADR-0006); its public name is Q-E's and arrives with its answer. Edited from the session; no specialist owns it. See `infra/README.md`. |
| `scripts/` | Small checks, for the hooks and the build. See `scripts/README.md`. |
| `.claude/agents/` | The generic agent fleet, a git submodule (ADR-0001). Its `CLAUDE.md` is the fleet's process manual. |
| `.claude/agents.local.md` | This project's answers to that fleet. |
| `.githooks/` | Version-controlled git hooks. `post-checkout` populates the fleet submodule in a new worktree; `pre-commit` and `pre-push` run the checks CI runs (`scripts/gates.py`). Activating them: Environment gotchas. |

Read `docs/` before proposing architecture. Where the plan is silent, that is a question
for `docs/08-open-questions.md`, not a gap to fill by typing.

## Standing constraints

These are decided. Changing one needs an ADR, not a commit.

- **The fleet is consumed, not forked.** A definition is edited in `Atomtomate/agents` and
  reaches here as a pointer bump; the overlay is the only place this repository tells the
  fleet anything (ADR-0001).
- **A decision is written down before it is built on.** A stack, a schema, an import seam:
  an ADR or an answered question in `docs/08` first, code second.
- **A written contract is the only path to a part's data.** No part reads another's database.
  Projects cooperate over one broker, each message with a written spec; how a project's own
  interface reaches its data is its own choice, HTTP or not. Inside the history-files service in
  `api/`, the importers reach the data through `services/` (ADR-0007).
- **A part that answers HTTP here commits its OpenAPI file, and CI checks it**; every client
  generates from it; `api/openapi.json` is the history-files service's. Regenerate it after any
  change to a service's surface (ADR-0006, point 3, kept for the parts here by ADR-0007).
- **What all projects share changes only by [`docs/design/changes.md`](docs/design/changes.md)**, so
  that a change found in one project reaches the others (ADR-0007).
- **One ingestion path.** Every source of the log produces the same draft event and exactly one
  service persists it; a new source is an adapter, never a second write path (ADR-0003, a rule
  of the history-files service).
- **One language per deployable.** Kotlin for the core and the topics written in Kotlin; every
  other part takes its language when it is built; nothing crosses a language boundary but a
  contract (ADR-0006, point 2, kept by ADR-0007).
- **The log holds no catalogue data.** Whatever a catalogue says about an item — its length,
  category, ISRC, per-track artists — is a cache row with a fetch date, refreshable and
  purgeable, never a column of the log (ADR-0003; `docs/02-domain-model.md` §4).
- **No item is merged across services.** An item is one source identity, merged within a
  service only on an identifier the service gives, never across services and never on a name
  (the owner, 2026-09-23; ADR-0003; `docs/02-domain-model.md` §3).

## Style

How code is written is the fleet's [`coding.md`](.claude/agents/coding/coding.md), for whoever
writes it and for the review (the owner, 2026-12-25: "Adopt all"). What stands here is this
project's own and applies everywhere; language-specific rules are in the directory's own
`CLAUDE.md`.

- **Every public module, class and function carries a docstring.** In the API it is enforced
  by the linter (ruff's `D1` rules, `api/pyproject.toml`), not left to good intentions; the web
  client has no docstring linter yet, and there the rule binds by review. Tests are exempt, a
  test's name being its documentation, and so are generated migration files.
- **Name the concept, not the type.**
- **No dead code.** Deletion is free; something nobody calls is
  a thing the next reader has to understand before they can ignore it.
- Wrap at 100 columns.

## Documentation structure

`CLAUDE.md` files are the operating instructions, one per meaningful directory, each
covering only what is specific to it. Do not restate a parent's rules in a child.

| File | Covers |
|------|--------|
| `CLAUDE.md` (this) | The project, the working agreement, standing constraints, style |
| `docs/CLAUDE.md` | How the written record works |
| `api/CLAUDE.md` | Running the API package: its venv and commands, Python conventions, what CI fails on |
| `api/src/constellate/CLAUDE.md` | The layering: what belongs in which layer and why, the `sources/` seam, the entry points |
| `api/alembic/CLAUDE.md` | Migration rules — small directory, dangerous mistakes |
| `api/tests/CLAUDE.md` | Testing conventions: the two backends, which checks are CI's alone |
| `core/CLAUDE.md` | Running the core, its contract-first rule, its conventions and layout |
| `web/CLAUDE.md` | The client's conventions — the generated client, its layer rule, how it is tested |
| `.claude/agents/CLAUDE.md` | Writing and using the agents (the fleet's; read here, edited there) |

When a rule changes, change it in the one file that owns it. A rule stated twice is a rule
that will eventually contradict itself.

## Environment gotchas

- **The hooks gate a commit and a push, and they are the same checks CI runs.**
  `.githooks/pre-commit` runs the fast half of what the staged change calls for,
  `.githooks/pre-push` runs what the build would; both ask `scripts/gates.py`.
  `python infra/ready.py` activates them. Past one, once: `--no-verify`.
- **`gh` is on PATH** on the dev machine and authenticated as the owner. **A long argument
  does not survive the shell**: PowerShell 5.1 mangles double quotes inside `--body` or
  `--jq`, and a quoted heredoc past a kilobyte or two with backticks or apostrophes fails to
  parse in the Bash tool or silently alters an escape — nothing in the chained call ran.
  Write the file with the Write tool, then `--body-file` or `python <file>`.
- **A lane's permission check can refuse an edit to a `CLAUDE.md` as self-modification**; a
  brief that asks for one says who applies it if refused, and the lane files the text, not waits.
- **The agent fleet is a git submodule at `.claude/agents/`, and `git worktree add`
  leaves it empty.** `.githooks/post-checkout` fills it once `core.hooksPath` is set
  (above). Without that, run `git submodule update --init .claude/agents` in the worktree
  by hand and start a *fresh* session. A session the app starts in a worktree it has just
  created can scan the roster before the hook has cloned the fleet: the sign is a first
  system reminder listing only the built-in agents while `.claude/agents/` is populated;
  the fleet manual's fallback says what to do meanwhile. Once a change to the fleet has
  merged there, the next PR here moves the submodule pointer with it, before or
  after its review (ADR-0001, revised 2026-12-23).
- **This clone has `extensions.worktreeConfig` on.** A config value — `core.hooksPath` included —
  can be set per worktree, so what one checkout reports is not necessarily true in another.
- **A throwaway worktree needs a short, unshared root.** `%TEMP%\claude\` is shared by
  concurrent sessions and a session scratchpad is deep enough to pass MAX_PATH; use a
  short path of your own (`C:\wt\<tag>`), and chain a probe's commands with `&&`.
- **Windows line endings.** `.gitattributes` forces LF in the working copy; the hooks are
  shell scripts and will not run with CRLF.
