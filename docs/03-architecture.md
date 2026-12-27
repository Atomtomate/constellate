# 03 — Architecture

> **The standard a change is held to.** What this page states was decided by
> [ADR-0006](adr/0006-a-core-with-topic-services.md), which since 2026-12-25 supersedes
> [ADR-0002](adr/0002-the-stack.md) and keeps its stack for the history-files service; where a
> detail waits on another question it names that question rather than guessing.

*Last updated: 2026-12-25*

## The system

> *Since 2026-12-27* the whole is described by [the general design](design/general.md)
> ([ADR-0007](adr/0007-separate-apps-over-a-broker.md)): separate apps that cooperate over a broker,
> none of which has to answer HTTP. What this section says holds for the parts in this repository.

Since 2026-12-25 ([ADR-0006](adr/0006-a-core-with-topic-services.md), accepted by the owner),
Constellate is a core program with a service per topic and a language per part; the main client is
its point 13. The plan the sessions build from is
[`reviews/system-shape/shape.md`](reviews/system-shape/shape.md).

```
  clients --HTTP--> front door (infra/stack/) --/core/health--> core (core/, Kotlin, Ktor)
                                              --later: /<service>/...--> a service per topic
```

What is built: the front door (Caddy, `infra/stack/Caddyfile`), which until sign-in passes only the
core's health and refuses every other route, and the core's skeleton, which answers
`GET /core/health`; `infra/stack/compose.yaml` starts both. What holds for every part:

- **Each part answers HTTP with JSON against an OpenAPI file it commits**, which CI checks against
  it and from which clients are generated: `core/openapi.yaml` for the core, `api/openapi.json`
  for the history-files service.
- **Each part has a base path of its own** (`/core`, and `/api` for the history-files service),
  which its contract names and the front door passes through unstripped.
- **The conventions below** (the error envelope, `X-Request-ID`, times in UTC, cursor pagination)
  hold for every part, as they are written for the history-files service.
- **No part reads another's database**; a broadcast, once a topic has one to make, goes through
  one broker (ADR-0006, point 14).

The rest of this page is the history-files service in `api/`: ADR-0002's stack, kept by ADR-0006
as one service. Its layering is the pattern inside every service.

> **Set aside since 2026-12-23** (ADR-0002's revision of that day): the poller, its scheduled task
> and the extension, wherever this page draws or names them. What is built and planned is the API,
> the store, the importers and the website, on a machine that Q-E decides anew.

## Shape

```
  website    --.
               +--HTTPS--> Caddy --> API process ----------.
  extension  --'           (the contract)                  |
  (later; Q-F)                                             |  each through
                                                           |  services/ and
  Spotify Web API <--asks-- poller ----------------------->+  repos/, in its
                            (one-shot, OS scheduler)       |  own process
                                                           |
  export files --read by--> importers -------------------->+
                                                           v
                                                       Postgres
```

Four moving parts, on a machine the owner controls (Q-E has placed the store and the poller, and
leaves the public URL and the proxy open):

- **The API process**: FastAPI, Python, package `constellate` in `api/`. It serves the contract
  and is the only way a client reaches the data.
- **The poller**: `python -m constellate.poll`, a one-shot command that asks each pollable source,
  or only the ones it is given, for what is new since the cursor it stored, ingests it, stores the
  new cursor and exits. The OS scheduler fires it, one task per interval, each naming the sources
  due then; it is the same code when the stack script, a test or the owner runs it. It stores its
  last successful run per source, so a poller failing silently cannot pass for a quiet day. Which
  sources are pollable, and how often, is the data-source documents' to say. Spotify's playback
  sampler, which the owner kept as an optional source, makes its own run a bounded sampling run
  that exits after a few minutes (ADR-0002's Consequences, settled 2026-09-23).
- **The store**: Postgres. At this scale, around half a million events over a decade, it needs
  indexes and nothing more: no partitioning, no time-series extension, no rollups. It has to be a
  service that starts with its machine, because the poller fires unattended.
- **The clients**: the website (React + Vite + TypeScript in `web/`, built to static files that
  Caddy serves), and later a browser extension in `extension/` for the seconds watched on
  desktop (Q-D; Q-F). Any app Q-F later names joins them on the same terms.

**Nothing polls a sleeping machine.** What leaves a source's short tail while the host sleeps is
recovered from that source's export, not from the poll; the one ingestion path below is what
makes that recovery add nothing twice.

## The seams

Three rules the whole design rests on. The root [`CLAUDE.md`](../CLAUDE.md) holds them as
standing constraints — the first as two, access and the committed file — and changing one needs
an ADR. This section says what each means for the design.

**The contract is the only path to data.** `api/openapi.json` is committed, checked in CI, and
generated from; every client is a consumer of the client generated from it, on equal terms. No
page is rendered with the database one import away, and no client gets an endpoint another
could not use. The poller, and an importer run as a command, are not clients: they are entry
points inside the API's own package, and they reach the data through `services/` as a router
does.

**One ingestion path.** Every source of the log — the Spotify poll, the Spotify export, the Takeout
file, the extension's request — is an adapter producing the same draft event, and exactly one
service persists it. Adding a source is one new adapter, never a second write path. Ingestion is
idempotent: a poll that overlaps the last one, or an export that repeats what polling already
stored, adds nothing twice. The draft event's fields are the domain model's (Q-C); the key that
recognises a polled play and an exported play as the same play is each data-source document's;
whether an import is a command or an upload through the website is Q-D's detail. Whichever, it
enters through that one service.

A catalogue-only source, such as `youtube-data-api`, is not a second write path, because it never
writes to the log. It sits behind `CatalogueAdapter`, the second protocol in `services/sources.py`
beside `SourceAdapter`: it yields catalogue facts for the cache, not draft events, and those facts
reach only `catalogue_cache`, through the one cache write. The log never depends on the cache
(`docs/02-domain-model.md` §4), which is why the rule can stop at the log; ADR-0002's revision of
2026-11-04 records that.

**One language per deployable.** Python for the API package — the API process, the poller, the
importers. TypeScript for the website, and for the extension as a deployable of its own. Nothing
crosses a language boundary but the contract.

## Layers inside the API package

Thin layers, one direction. The value is that the middle ones know nothing about HTTP or SQL.

```
api/        routers, request and response schemas, the error envelope
services/   use cases; orchestrates repos, domain, and the interfaces sources implement
repos/      queries: the only module that knows SQL
models/     SQLAlchemy tables: the database's shape
domain/     types and rules, the draft event among them; no I/O of any kind
sources/    one adapter per source: HTTP or a file in, draft events or catalogue facts out; no SQL
```

- **Dependencies point one way**: `api/` → `services/` → `repos/` → `models/`. A router that
  imports from `repos/` has skipped a layer.
- **`domain/` is usable by anything and imports none of the four** — not `models/`, not
  `repos/` — because the ORM is the database's shape and the rules are not.
- **`sources/` is reached only through an interface `services/` declares.** Nothing in the four
  layers imports a module of `sources/`: a service calls the interface, and an entry point hands
  it the concrete adapter. One source's outage then degrades that source and nothing else. A
  source knows an external API or a file format, and imports only `domain/` and the leaves: it
  satisfies the interface structurally rather than by subclassing it, so neither `services/` nor
  `sources/` imports the other.
- **Outside the layers, a module is a leaf or an entry point.** A module anything reaches, an
  entry point included (`config.py`, `db.py`, `logging_config.py`), is a leaf, usable by
  anything and importing none of the four. A module nothing reaches is an entry point, above
  `api/`: `main.py` wires `api/` together, and the commands may reach `services/`: `poll.py`, the
  poller, `enrich.py`, the catalogue lookup, `sessions.py`, the sign-in sessions, `export.py`, the
  plain-format export, and any importer. Nothing imports an entry point.

`scripts/check_layering.py` enforces this, ported to package `constellate` and given a rule for
`sources/`, which the sibling's check had no place for: a port that changed only its constants
would pass both an adapter importing `repos/` and a service importing an adapter, so the port
carries a test for each under `scripts/tests/`. It runs in CI (`record.yml`) and from the
pre-commit hook. The per-layer rules in detail are
`api/src/constellate/CLAUDE.md`'s, and this page stays the summary it expands; the website's
own layer rule is `web/CLAUDE.md`'s, enforced by `web/src/layering.test.ts`.

## Conventions

The API's conventions, settled 2026-10-05 by the owner with the scaffold PR's plan
(`docs/reviews/scaffold/impl-director.md`, decision 1): the sibling project's, as they are. They
are settled before the first endpoint because every client generates from the contract, so a
convention changed later is a change to every client. What holds them is `api/openapi.json`; this
section is where their meaning is written. Paths in it are inside the API package,
`api/src/constellate/`.

**One origin, the API under `/api`.** The website and the API share one origin, and a reverse
proxy in front of both — `web/vite.config.ts`'s in development, Caddy on the rig once Q-E names
it — decides per request which answers: everything under `/api` is the API's, and the website
owns every other path, so neither side keeps a list of the other's routes. Every path in the
contract is relative to that base — `GET /health` is `GET /api/health` from a browser — and
everything the API serves moves with it, FastAPI's `/docs` included, since one route left at the
root is a one-entry path list. Three parts carry it, and a test under `api/tests/` holds each:
`main.py` passes `root_path="/api"` to the `FastAPI(...)` constructor, not a `--root-path` flag a
launch path can forget, so routing, redirects and the docs page all know the prefix; the proxy
passes the prefix through unstripped — Caddy `handle`, never `handle_path`; no `rewrite` in the
Vite proxy — because Starlette builds a trailing-slash redirect's `Location` from the request
path without re-adding `root_path`, and behind a stripping proxy `/api/health/` would redirect to
a bare `/health`, into the website's half of the origin; and the contract declares
`servers: [{"url": "/api"}]` explicitly, passed to the app from the same constant as
`root_path`, because FastAPI otherwise derives that entry only inside the `/openapi.json` route
at request time, so `app.openapi()` — which `export_openapi.py` calls — would not carry it and
the committed spec would differ from the served one through the one door the contract check
cannot see. `openapi-fetch` does not read
`servers`, so on the web side the prefix exists in one place, `web/src/api/client.ts`'s
`baseUrl`.

**One error envelope.** Every error, whatever raised it, leaves in one shape:

```json
{"error": {"code": "not_found", "message": "...", "fields": [...]}}
```

`fields` is present only on a malformed request, as a list of `{"location": [...], "message"}`
naming each offending part; otherwise the key is omitted. `code` is a closed set, a `Literal` in
`api/errors.py`, so that it reaches the contract as an enum and a generated client can switch on
it exhaustively; stated as prose, each client would hand-copy the strings and drift alone. The
scaffold ships the generic codes:

| `code` | Status | Means |
|--------|--------|-------|
| `invalid_request` | 422 | Unreadable: a malformed body, a bad parameter. Carries `fields`. |
| `not_found` | 404 | The thing referenced does not exist. |
| `conflict` | 409 | Collides with something that already exists or is under way. |
| `unauthenticated` | 401 | The caller has no live session (ADR-0004). |
| `forbidden` | 403 | Signed in, but not allowed. |
| `internal_error` | 500 | Nothing more specific caught it. A fixed message, never the exception's text, so no stack detail reaches a client. |

A product code is added by the endpoint that needs it, in the same `Literal` and in this table.
The sibling's `rule_violated` — 422, well-formed but breaking a rule — is the shape of the first
one, which arrives with the first rule a request can break (`docs/02-domain-model.md`); two 422s
sharing a status is deliberate, since 422 *is* "well-formed but semantically wrong", and the
`code` separates them. Where the codes come from: `services/errors.py` holds one exception class
per code except `internal_error`, each carrying no status of its own; `api/errors.py` maps class
to status and code in one place, registers the handlers, and maps the few `HTTPException`s
Starlette raises itself (an unroutable path, a rejected dependency) back to the same codes by
status; a status the table does not list — Starlette's own 405 for a wrong method, or 413 for a
body over the limit — travels as `invalid_request` with that status, the nearest generic code,
until an endpoint advertises otherwise. A router raises a service error and never an `HTTPException`, and attaches `RESPONSES`
so the contract advertises the error statuses it can return — without that the spec claims 200
and 422, and every 404 is invisible to codegen.

**Cursor pagination.** A list endpoint takes `cursor`, an opaque string absent on the first page,
and `limit`, bounded, with a default the endpoint states (the sibling's: 50, at most 200), and returns
`{"items": [...], "next_cursor": ...}` — `next_cursor` is the string to pass back as `cursor`
for the next page, and `null` on the last. Keyset, never offset: the cursor encodes the sort key
of the last item returned (base64 of it, in a module beside the router, as the sibling's
`api/cursor.py`), so a page costs the same at the end of a decade of events as at the start, and
a row that arrives between two fetches — a poll landing mid-scroll — does not shift the pages
behind it. A client never reads inside a cursor, and a malformed one is `invalid_request`. A
keyset cursor only works over an order the endpoint fixes, so the order of a returned list is
the endpoint's, published in its description, and no client re-sorts it. This cursor is a page's
position in a response and nothing else; the *source cursor* of `docs/02-domain-model.md` is a
different thing with a shared word. The one departure is a ranking: `/totals/creators` and
`/totals/items` return the top N by `limit` and carry no cursor, because a keyset over a computed
sum shifts as events arrive.

**Times.** Every instant on the wire is ISO-8601 in UTC with a trailing `Z` —
`2026-10-05T14:00:00Z` — in a response and in a request alike. In the package an instant is an
aware `datetime` in UTC and Pydantic writes the `Z`; a naive one is a bug. One configured zone
buckets an instant into a local day (`docs/02-domain-model.md` §8): a local day, where an endpoint
returns one, is a date, and the instants it was built from travel as above.

**`X-Request-ID`.** Every response carries an `X-Request-ID` header: an opaque id minted per
request by an ASGI middleware in `api/request_id.py`, never read from the request, and the same
id on every log line the request writes, so a client's report of a failure matches one line of
the server's log. It is declared once in the contract, under `components.headers`, and
referenced from every operation's responses, so a generated client sees it. The 500 path sets
the header itself, because Starlette sends an unhandled error's response outside the
middleware's wrapped `send`; the module says so where it does it.

**Bodies and caching.** A body a route reads is at most 4 KiB, one constant in
`api/body_limit.py`. What an endpoint behind the session returns is `Cache-Control: no-store`, so
the browser keeps no copy of it (`api/deps.py`).

**Health.** The scaffold's two endpoints, and the first the conventions apply to. `GET /health`
answers `200 {"status": "ok"}` and touches no database: the process is up. `GET /health/ready`
answers `200 {"status": "ready"}` after one `select 1` through the session dependency: the
process is up and can reach its database — and that `select 1` is the one sanctioned SQL outside
`repos/`, named as such in `scripts/check_layering.py`. A database that does not answer is a 500
in the envelope, `internal_error`, which is what a probe for whatever keeps the process running
wants to see. Both carry the request id; neither is paginated or carries a time.

## Not decided here

Named so nobody fills the gap by typing:

- How often the poller samples: Spotify's unpublished quota sets it, once M1 has measured it
  (`01-data-sources-spotify.md` §2).
- The public URL and the rig's proxy: Q-E, whose store half is answered.
