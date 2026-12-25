# The backend's languages, task by task

*2026-12-25. A comparison for the owner. Nothing in it is decided.*

On 2026-12-25 the owner reopened ADR-0002's choice of Python for the backend. The project may use
more than one language, Python for some tasks and others where they fit better, so each task is
judged on its own. Asked again the same day, the owner added that the question is not speed: in
their view Python is a poor language for a project of some size. So for the serving API, where
the code will grow, the first criterion is how a language holds up as the code grows. Then: the
backend kept apart from the presentation by the contract; responsiveness; cost to reach and keep.

## What exists, and what is frozen

`api/src` holds 5,622 lines of Python, `api/tests` 5,678, the migrations 441.

| Purpose | Code | Tests | Future |
|---------|-----:|------:|--------|
| Sign-in and plumbing (1) | 1,420 | 1,220 | Needed by whatever serves the collection |
| Reading history files (2) | 2,520 | 2,640 | Stays: the collection picks from these files |
| The record: timeline, totals | 1,120 | 740 | Stays, nothing added (`docs/00`) |
| YouTube lengths; export of plays | 490 | 600 | Stays as it is |

(1) Error envelope, request id, logging, settings, cursor, body limit. (2) Two readers, matching,
the one ingestion service. Nothing of the collection is written. #74's proposal gives the
collection tables of its own with no key into the record: neither side knows the other.

## How large it becomes

The design ledger names about fifteen topics, each with its own tables, glance, editing that keeps
old values, and search; then jobs. As a yardstick, the record's two read surfaces over three tables
took 1,120 lines, and #74's trial of a shallow collection 184 lines of endpoints. A topic as deep
as the design asks is estimated at 1,500 to 2,500 lines of code, and as many of tests; the
collection's common parts (topics, search, kept history, its export) at about 1,000.

- **Five topics**: the collection 8,500 to 13,500 lines; the backend with today's code 14,000 to
  19,000, about twice that with tests.
- **Fifteen topics, three jobs**: the collection 24,000 to 39,000; the backend 32,000 to 47,000,
  about twice that with tests.

Mid-sized: large for one owner whose code agents write in parallel lanes, small beside the systems
languages are usually argued over. Nearly all the growth is in the collection, not yet written.

## How each language holds up as the code grows

**Python, as this repository uses it.** Type hints are required by convention and written
everywhere, but **nothing checks them**: there is no type checker in `api/pyproject.toml`, the
hooks or CI. Run once now, mypy 2.5 finds 57 errors in 68 files and pyright 1.1 finds 59. The
few I read were not bugs: 22 are where SQLAlchemy's types and their use disagree, most others
values the code knows are present and the checker cannot see. They show what tests and care hold,
not a tool. What the repository adds: ruff (undefined names, some bug patterns, docstrings);
`scripts/check_layering.py`, 590 lines reading the imports, since Python cannot make a module
private to its package; tests as long as the code; a second test backend, which answers for the
database, not the language. A strict checker in CI would catch most of what TypeScript's compiler
catches. What stays: typing is opt-in and loosens quietly where a library is untyped, renames
across many files are less sure than in compiled languages, and boundaries stay a script's.

**TypeScript on Node.** Strict checking is the ecosystem's norm, and this repository already runs it
for the web client. The checker is strong on data shapes (unions, null) and renames across files
are reliable. Types vanish at run time, so input is checked at the edges (zod, which also writes
the OpenAPI file). Boundaries are no better held than in Python: a lint rule or a test, as
`web/src/layering.test.ts` does now. npm's dependency trees churn more than PyPI's.

**Go.** The compiler cannot be switched off; `internal/` packages and the ban on import cycles hold
part of the layering in the language; one binary; tooling settled for a decade. Against it: more
lines per endpoint, nil instead of an optional type, no unions; SQL-first with generated typed
queries (sqlc) rather than an ORM. A third language in the project.

**C# on .NET.** The strongest of these on this criterion: nullable reference types, `internal` per
assembly, refactoring tools that carry a change across a solution, EF Core migrations with a check
for model changes like Alembic's, OpenAPI built in. A heavier runtime, and a third language.

Not considered seriously: Kotlin and Java (as C#, plus the JVM's memory and Gradle); Rust (the
strongest guarantees, the slowest to change for one user's forms and lists).

**What this says.** The owner's view holds for Python *as this repository uses it*: unchecked hints
and a boundary script are not what a 30,000-line backend should rest on. It holds less against
Python with a strict checker, which closes most of the gap; what is left is real but moderate.

## Responsiveness, measured

The existing API on Postgres 17 with 100,000 plays, over HTTP, 200 times each: `/health` 1.0 ms;
`/events`, 50 plays, 11 ms, 4 of them in Postgres; `/totals/creators` 69 to 120 ms, about 90% in
Postgres; ten requests at once 68 ms on four workers. A faster language could win at most about
7 ms per read, which decides nothing. The scripts are in the pull request's text.

## Task by task

**(a) The serving API for the collection**: topics, glances, search, entries and their editing,
sign-in. (The Share button lands on a page of the website, which calls this API.)

- *Python with a strict checker added.* Nothing redone: 60 to 90 places fixed (mypy's strict mode
  finds 84), one CI step. Weaker than the rest on the first criterion, as above.
- *TypeScript, as a service of its own beside the record's Python service.* Under #74's proposal
  the collection shares no tables with the record, so nothing is rewritten: the record keeps its
  history lists, the collection starts in the new language. Costs: the plumbing again (about 1,400
  lines and tests), sign-in shared by the two (Caddy can ask one before passing to the other), two
  contracts and clients, a CI workflow, a row in the ownership map. No third language. A check
  keeps the web from importing the server's types. ADR-0002 turned TypeScript down end to end for
  reasons this split avoids: server code beside components, history parsing out of Python.
- *Go or C#, as a service of its own.* The same split and costs, stronger on the first criterion,
  plus a third language and toolchain for the owner and the fleet.

**Leaning: TypeScript, as its own service.** It buys most of what Go and C# buy, at the cost of a
rewrite of nothing and no third language. If the owner prefers the cheapest path, Python with a
strict checker is sound at this size; the evidence does not make it a mistake.

**(b) Storage and migrations.** Postgres stays. Each service owns its tables and migrates them in
its own language: Alembic for the record, unchanged; the TypeScript ORM's tool for the collection,
which must show a drift check like Alembic's before it is picked. **Leaning: with (a).**

**(c) Reading history files, later their patterns.** 2,520 lines and 2,640 of tests that work, in
the language with the tools for files and analysis; frozen in scope. **Leaning: Python, as is.**

**(d) Jobs that run by themselves**: Health's studies, Software fed from git. They feed the
collection, so they live with it, as commands of its service in its language, reaching its
services directly. A job that needs Python's libraries is a client of the collection's API,
which first needs a credential carried in a header (Q-F leaves it open). **Leaning: with (a); Python
only where a job needs it.**

**(e) The project's own checks and setup**: Python scripts, staying as they are.

## Summary

| Task | Leaning | Changes in ADR-0002 and the constraints | Redone, risk |
|------|---------|-----------------------------------------|--------------|
| (a) API | TypeScript, own service | Several (3) | ~1,400 lines, tests; the glue (4) |
| (a), cheapest | Python, strict checker | A dated note; checker in CI | 60–90 fixes |
| (b) Migrations | per service | Within (3) | None |
| (c) History files | Python | None | None |
| (d) Jobs | with (a) | None beyond (3) | None now |
| (e) Checks | Python | None | None |

(3) Two deployables: Python for the record's service, TypeScript for the collection's; each the
only path to its own tables; two committed contracts; `docs/03`'s one `/api` base gains a prefix
per service; #74's proposal names the new service as its tables' owner. (4) The risk is the glue:
shared sign-in, two clients in the web, the contract's conventions implemented a second time.

## The question for the owner

**In which language is the collection's API written, the part where nearly all the growth is?**

1. **TypeScript, as a service of its own; Python keeps the record, history files and checks.**
   Strict typing from the first line; nothing rewritten; two languages. Costs plumbing and glue.
2. **Python, with a strict type checker made part of CI.** The cheapest; closes most of the gap
   the owner sees. Typing stays opt-in and the boundaries a script's.
3. **Go or C#, as a service of its own.** The most the compiler holds; the same costs as 1, and a
   third language.

**Leaning: 1.** Where unsure: the size estimate is a range from two yardsticks, not a measurement;
and between 1 and 2 the difference is real but moderate, so either is defensible.
