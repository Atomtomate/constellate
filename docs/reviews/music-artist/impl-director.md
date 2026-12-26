# Music: keep an artist you chose — plan

*2026-12-26, `impl-director`, from `main` at `859ab5e`. Examples are invented.*

## Questions for the owner, before anyone starts

*The coordinator, 2026-12-26: Q1 and Q2 are asked on the owner's desk. Q3 is not asked: the map as
the owner approved it on 2026-12-25 gives all of `core/` to `impl-backend`, so option A holds, and
steps 2 and 3 below are one `impl-backend` lane.*

**Q1. Which details does an artist get at the start? (Q-I, and Q-H with it.)** The first table
waits on it. In every option the name is the owner's own text, which closes Q-H as leaned and needs
no music service; themes wait, since whether a theme is Music's or shared by all topics is open.
**A.** Name, rating (1 to 5) and note as fixed fields; fields the owner adds and takes away come
with the form session; smallest, and a cheap data move later while artists are few. **B.** #74's
editable fields now, as Music's `detail` and `artist_detail`, rating and note the first two: no
migration per new field, about 150 lines more for machinery no screen uses yet. *Leaning A.*

**Q2. Confirm ADR-0006's points 4, 5 and 12, changed on review.** The piece builds on them: Music's
tables in the core's database (4); the address `constellate:<id>`, the core recording which part
holds each id (5); the core's interface to a topic as an in-process call (12). The contract's
`address` and the core's address table wait on it. **A.** Confirm all three. **B.** The accepted
text's address, naming the topic: no address table, but an artist that moves topic changes address.
**C.** Hold the piece until #90's revisions are read. *Leaning A.*

**Q3. Who writes the core's migrations and database code?** The map gives all of `core/` to
`impl-backend`; changing it changes what a session may do. **A.** As it reads: one lane, no
hand-off. **B.** ADR-0002's SQL line inside `core/`: `impl-database` owns each module's `repos/`,
migrations, database setup and tests (one overlay sentence); one hand-off more, the schema reviewed
apart from the routes. *Leaning B.*

## The piece

The core's first topic module, Music, stores an artist with a rating and a note and gives it back
with an id and a permanent address; the core records which part holds each address. **Done when**,
from outside: a core on an empty database answers `POST /core/music/artists` with 201 and `address`
= `constellate:<id>`; `GET /core/music/artists/<id>` returns the same artist, also from a second
core process on that database; both exchanges validate against `core/openapi.yaml` as their own
operation; through the front door both routes still answer 404 (ADR-0006, point 8).

## The contract first (`core/openapi.yaml`, additive, version 0.2.0)

`POST /music/artists` takes `ArtistDraft`: `name` (required, 1 to 200 characters), `rating`
(integer 1 to 5, optional), `note` (up to 10,000 characters, optional); it answers 201 `Artist` with
`Location`, or 422 `invalid_request` with `fields`. `GET /music/artists/{id}` answers 200 `Artist`,
404 `not_found` for an unknown id, 422 for a non-UUID. `Artist`: `id` (UUIDv7), `address`, `name`,
`rating` and `note` (`null` when not given), `added_at` (UTC, `Z`). All fields required with
`additionalProperties: false` is a **constraint**: else the validator passes any answer and the test
cannot fail. `ErrorBody.error` gains an optional `fields` (`docs/03`). Bounds are sketches.

```json
POST /core/music/artists  {"name": "An Invented Band", "rating": 4, "note": "Live, not records."}
201 {"id": "0194f3a2-7c1e-7b2a-9d4e-3f5a6b7c8d9e",
     "address": "constellate:0194f3a2-7c1e-7b2a-9d4e-3f5a6b7c8d9e", "name": "An Invented Band",
     "rating": 4, "note": "Live, not records.", "added_at": "2026-12-26T14:00:00Z"}
```

## The data (if Q1 is A)

`core.address` (`id uuid` key, `part text`, `registered_at timestamptz`); `music.artist` (`id uuid`
key, `name text not null`, `rating smallint null` checked 1 to 5, `note text null`, `added_at
timestamptz not null`); no foreign key across schemas or into the log. Address rule (`shape.md`):
mint, register (repeatable), then save; **test**: a refused registration leaves no artist.
**From #74** it keeps the collection's own tables with no key into the log, the name as the owner's
text, UUID ids; it leaves kinds, editable fields (unless Q1 is B), `entry_link`, themes, the four
keeping rules, `owner_id` and its reading of `docs/02` §3, untouched since an artist here holds no
service identity (Share brings that back).

## First-time choices, decided here (the owner's are Q1 to Q3), with what was set aside

1. **Database access**: Exposed's DSL, HikariCP, the Postgres JDBC driver, only in `repos/`. Not
   jOOQ: its types are generated from a live schema, a database in every compile.
2. **Migrations**: Flyway, plain SQL, one location and history table per schema, run at start-up,
   the core's first. Not Liquibase: a second language for what SQL says.
3. **Where**: the core's own database `constellate_core` (point 4), one Postgres schema per part.
   Not prefixed names in `public`: a schema is what a topic takes along when it moves out.
4. **Tests' database**: a running Postgres named by `CONSTELLATE_CORE_TEST_DATABASE_URL`, a
   throwaway database per run (`api/tests`' pattern); unset, those tests skip loudly locally and
   fail in CI. Not Testcontainers: cloud sessions, where lanes build, have no Docker daemon.
5. **Topics and the build rule** (point 12): Gradle modules `:server`, `:topic` (what the core
   offers a topic; today address registration) and `:music`. A topic depends only on `:topic`, and
   only `:server` on topics, through one list; a build check refuses any other edge, tested per
   forbidden direction. Not an import-scanning test (Konsist): it reads text after the compile.
6. **Paths** `/core/music/...` in the one contract. Not a `/music` base: two bases in one contract.
7. **The stack** gets its own Postgres container, unpublished. Not the root compose's server via
   the host: CI lacks `host.docker.internal`, and on the dev PC that server is the sibling's.
8. **No owner column**: built for the owner alone (ADR-0006, Context); one column later.

## Who builds what, in order (Q3 B; under A, steps 2 and 3 are one `impl-backend` lane)

0. **Session**: the answers into `docs/08`, Answered (no ADR: ADR-0006 permits), before code; the
   `constellate_core` role and database in `infra/postgres/init-constellate.sql`; a Postgres
   service and the test variable in `core.yml`; a `db` service in `infra/stack/compose.yaml`; a
   Postgres the lanes reach (in the cloud, the installed 16, started by hand); the overlay sentence.
1. **`impl-backend`, structure**: `:topic`, `:music`, the list of topics, the boundary check and its
   tests. **Hands over** a `:music` that builds, and `Addresses.register(id, part)` in `:topic`.
2. **`impl-database`**: settings (`CONSTELLATE_CORE_DATABASE_URL`, user, password), the pool,
   Flyway, both migrations, the address repository in `:server` implementing `Addresses`, the
   artist repository, test-database support, repository tests. **Hands over**
   `ArtistRepository.insert`/`find` on the columns above, and a migrated-empty-database fixture.
3. **`impl-backend`**: the contract first; Music's domain, service (mint, register, save) and
   routes, wired into `Application.core()`; `fields` in the envelope; HTTP tests validating each
   exchange as its own method, path and body (CoreTest's helper validates all as `GET /health`).
4. **Session**: both routes into `check.sh`'s refused list (Caddyfile unchanged); `core/CLAUDE.md`,
   `where-things-stand.md`, a dated note in `docs/02` §5 pointing at Music's tables.

## Size, test time, verification

About 1,035 lines: Kotlin 365 (step 2: 175, step 3: 190), tests 340, contract 100, Gradle files,
catalogue and boundary check 120, stack, `check.sh`, init SQL and `core.yml` 50, docs 60; past
1,300 carries its reason. `./gradlew test` under 15 s warm (6 s today), under 90 s cold in CI (55 s
today). The stack check: the core up and migrated within `check.sh`'s 30 s retries.

The done-when test; the 422s (no name, rating 0 and 6, an unknown field); the 404; the address
rule; `address` = `constellate:` + id, a version-7 UUID; the boundary tests. Each new test is seen
to fail once (`address` renamed, the registration dropped, `:music` depending on `:server`). On
real Postgres: CI's 17, the stack's container via `check.sh`, the dev PC's server once by hand.

## Not in scope

Any screen; Share; YouTube and channels; links, an address-resolving route and the "gone" rule; a
background worker; any call to a music service; themes; editing or deleting; a list, search or
pagination; the collection's export and backup (needed before real use); opening the front door to
these routes; sign-in; a Kotlin layering check; any change to `api/`.
