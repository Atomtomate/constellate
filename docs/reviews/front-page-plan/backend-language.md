# The backend's languages, task by task

*2026-12-25. A comparison for the owner. Nothing in it is decided.*

On 2026-12-25 the owner reopened ADR-0002's choice of Python for the backend. They asked for the
alternatives to be compared, and said the project may use more than one language: Python for some
tasks, and other languages where they fit better. So each task is judged on its own. The order of
judgement is the owner's: concise code that is easy to extend, with established patterns; backend
and presentation kept apart by the contract, so other programs can use the backend;
responsiveness; and what it costs to get there and to keep.

## What exists

`api/src` holds 5,622 lines of Python and `api/tests` 5,678; the migrations add 441. By purpose:

| Purpose | Code | Tests | Carries over to the collection? |
|---------|-----:|------:|---------------------------------|
| Sign-in and plumbing (1) | 1,420 | 1,220 | All of it, in any Python API |
| Reading history files (2) | 2,520 | 2,640 | Yes: the collection picks from them |
| The record: timeline, totals | 1,120 | 740 | Stays, nothing added (`docs/00`) |
| YouTube lengths, a cache | 350 | 320 | Only if lengths are shown again |
| Export | 140 | 280 | No: it writes plays only |

(1) The error envelope, request id, logging, settings, cursor and body limit. (2) The two readers,
the matching, and the one ingestion service.

Nothing of the collection is written. Around the code: `api/openapi.json` is exported from the
code and checked in CI, and the web client generates from it; `scripts/check_layering.py` (590
lines) reads Python imports to hold the layers; the suite runs on SQLite in the hooks and again on
Postgres in CI, with an Alembic round trip and drift check; the overlay's ownership map names the
Python package's directories for `impl-database` and `impl-backend`. The fleet's definitions could
not be read in this session, so how far they assume Python is not checked here.

## The backend's share of a page, measured

The existing API, served by uvicorn from this four-core container, on Postgres 17 seeded with 2,000
artists, 20,000 tracks and 100,000 plays over three years (a decade of the owner's history is about
half a million). Each request repeated 200 times over HTTP; the Postgres share is every database
call timed inside the process, and Python's is the rest. Ranges are two runs. The scripts are in the
pull request's text.

| Request | Answer | Median | Of which Postgres | Of which Python |
|---------|-------:|-------:|------------------:|----------------:|
| `GET /health`, no database | 15 B | 1.0 ms | none | 1.0 ms |
| `GET /events`, 50 plays, 5 queries | 21 KB | 11 ms | 4 ms | 7 ms |
| `GET /totals/periods`, by week | 4 KB | 11–14 ms | not split | not split |
| `GET /totals/creators`, a sum over every play | 8 KB | 69–120 ms | about 90% | 12 ms |

Ten requests to `/events` at once, as a front page fetching its glances: the last one answered after
108 ms with one worker process and 68 ms with four (median of 30; the client ran on the same
machine). One worker used about 90 MB of memory.

What this says. A glance-sized read spends about 7 ms in Python. A faster language could win at
most those 7 ms per request, and on the burst of ten between about 20 and 70 ms, depending on how
many workers share it; the slow endpoint is slow in Postgres, which no language changes, and an
index or a kept sum would. In the front page's plan the glances do not hold up the first paint:
they fill in their places after it. Seven milliseconds is less than one frame, and the network's
round trip comes on top whatever the language. So responsiveness is not a reason to choose any
language here; worker processes, queries and the size of the answers are the levers.

## Task by task

**(a) The serving API for the collection**: topics, glances, search, entries and their editing,
sign-in. The Share button does not add a task of its own: the phone's share lands on a page of the
website, which calls the API to make an entry.

- *Python, FastAPI, as it stands.* One Pydantic model is the validation, the schema and the
  contract at once; SQLAlchemy and Alembic are the established pair. The 1,420 lines of plumbing and
  their tests carry over, and so does every check. Sync endpoints in a thread pool, several worker
  processes for parallel glances.
- *TypeScript on the server* (Node with Hono or Fastify, zod schemas that also write the OpenAPI
  file, Drizzle or Kysely). About as concise, and the owner reads one language on both sides. But
  the plumbing, its 1,220 lines of tests, the layering check and the migration checks are written
  again, and one language on both sides invites the web client to import the server's types
  instead of generating from the contract, which a check would then have to forbid. If the history
  readers stay Python, they can no longer call the API's services; they become clients that post
  to an ingestion endpoint, with a credential carried in a header, which Q-F leaves undecided.
- *Go* (chi, sqlc, a contract-first generator). The fastest of the three and one binary to host,
  but more code per endpoint and nothing of today's carries over; its strength is the one the
  measurement says is not needed.
- Not worth a line: Rust and the JVM languages (more code and build machinery for one user); C#
  and Elixir (good tools, but new to the project with no gain over the three above).

**Leaning: Python.** It is the only option that is not a rewrite, and the measurement removes the
one reason to pay for one. Honestly, TypeScript would work too: the cost is the rewrite and a second
way into the data for the readers, not a weakness of the language.

**(b) Storage and migrations.** Postgres stays, by the owner's earlier word. The migrations follow
the API's language, because they are checked against its table models: Alembic with Python, the
ORM's own tool with TypeScript. Plain SQL migrations under a neutral tool (dbmate, for one) would
belong to no language, but lose the check that the models and the database agree. **Leaning:
whatever (a) is; Alembic if Python.**

**(c) Reading history files, and later the patterns in them.** Now and then, a zip of JSON or HTML,
read, matched and stored. Python as it stands: 2,520 lines and 2,640 lines of tests that work, in
the language with the established tools for files and for analysis (the standard library's zip
and JSON, later SQL or a dataframe library for patterns). Rewriting them in another language gains
nothing a user would see. **Leaning: Python, unchanged.**

**(d) Jobs that run by themselves**: studies for Health kept up to date, Software fed from git.
Each fetches from outside, turns it into entries, and stores them. Python: the literature services
have established Python clients, and git is a command or an API either way. Any other language
fits only as a client of the API, which needs the header credential above. A job that is a few
lines of shell around `git log` would be fine too. **Leaning: Python, as commands inside the
package like today's importers; another language only where a job needs one, and then as a
client of the contract.** That is where "more than one language" pays without a rewrite.

**(e) The project's own checks and setup**: Python scripts, staying as they are.

## Hosting on one rented Linux server

Any of the options runs there behind Caddy, beside Postgres: Python as a virtual environment and
uvicorn under systemd, about 90 MB per worker as measured; Node the same shape; Go one binary.
None decides the choice. Which server it is remains Q-E's.

## Summary

| Task | Leaning | Changes in ADR-0002 and the constraints | Redone, risk |
|------|---------|-----------------------------------------|--------------|
| (a) API | Python | None; a dated revision records this comparison | None |
| (a), if TypeScript | TypeScript | Stack superseded (3) | ~3,000 code, ~2,000 test lines (4) |
| (b) Migrations | with (a) | None, with Python | None |
| (c) History files | Python | None | None |
| (d) Jobs | Python; others as clients | A dated note (5) | None now |
| (e) Checks | Python | None | None |

(3) "Python for the API package" becomes TypeScript, and importers reach the data as clients of
the API instead of through `services/`. (4) The plumbing, the record and the migrations, with the
layering and migration checks and the overlay's map; the contract's conventions are implemented
again, and lengths and export too if kept. The risk is in that re-implementation: the conventions'
edge cases are what today's tests pin down. (5) A job in another language is its own deployable and
a client of the contract, and the header credential is decided before the first one.

## The question for the owner

**Which language serves the collection's API, the part every other task depends on?**

1. **Python, as it stands; other languages per task where a task needs one, always through the
   contract.** Keeps 1,420 lines of plumbing, every check and the ownership map; nothing is
   rewritten. The measured cost of Python is about 7 ms per read, below a frame.
2. **TypeScript on the server; Python stays for the history files and the jobs, as clients of the
   API.** One language for the website and its backend. Costs the rewrite above, a new ingestion
   endpoint and the header credential before the readers work again, and a check that keeps the
   two sides apart.
3. **Go for the API.** The fastest, for a speed the measurement says is not needed, and the most
   code; the same rewrite and the same client path for the readers.

**Leaning: 1.** Unsure only in one place: if the owner expects to write much of the backend
themselves and would rather think in TypeScript, 2 is a sound choice whose cost is paid once.
