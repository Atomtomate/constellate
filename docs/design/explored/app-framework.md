# The app framework and shared library: explored detail

Layer 3, 2026-12-27. One worked-out variant, produced under review. It is not the design, and
nothing in it binds. Up: [the app framework](../app-framework.md).

> The storage part below is the variant the owner called overcomplicated. An existing solution
> is preferred to it.

Numbers marked * are guesses.

## Possible modules

| Module | Holds | Runs on |
|---|---|---|
| `kit-model` | `Address`, `Locator`, `Revision`, the states of a foreign part, the error codes | Server, PC, Android |
| `kit-exchange-api` | `Exchange` (query, command); functions that take the app's own functions: `serveDomain` (the standard `describe`, `get` and health), `readChanges` (the reader's steps); `NoExchange` (running alone); `InMemoryExchange` (tests without a broker) | Server |
| `kit-exchange-nats` | `NatsExchange` | Server |
| `kit-storage` | `Database` (write and read blocks), `Outbox`, the revision statements, the epoch, `reconcile`  | Server |
| `kit-storage-postgres` | The Postgres implementation: the tables, the outbox and its relay | Server |
| `kit-http-server` | A Ktor set-up: error envelope, request id, health route, the bytes endpoint | Server |
| `kit-http-client` | A client set-up that passes the request id on | PC, Android |
| `kit-ui` | `Shell`; a `Piece<State, Intent, Effect>` helper; `DraftStore`; debounced text editing; a picture loader per app. | PC, Android |
| `kit-structure` | The app structure: the four places and the thread models | Server, PC, Android |
| `kit-test` | The run-alone test, the catalogue checks, picture-test helpers | Tests |

## Storage

| Term | Definition |
|---|---|
| Block | One database transaction, written as a plain function |
| Revision row | The one row a thing has for life in the library's `revision` table: its version and whether it is gone |

| # | Requirement |
|---|---|
| D1 | A block waits for nothing but the database, touches nothing outside the database, and may be run more than once |
| D2 | A write block runs at isolation level `SERIALIZABLE`. On a serialization failure or a deadlock (SQLSTATE 40001, 40P01) it is run again, up to 3 times*; after that the command answers `conflict` |
| D3 | A read block runs as `REPEATABLE READ READ ONLY`: one snapshot |
| D4 | Every change to a thing, whoever makes it (a command, the interface, a job), goes through the revision statements below and carries the version its decision read |
| D5 | A change reader stores a copy with the one statement below, and writes whatever it derives from the copy in the same block |
| D6 | What an app keeps in memory is a copy of committed data, replaced only by a higher revision. A decision is never held only in memory |
| D7 | A block's connection has a lock timeout (5 s*) and an idle-in-transaction timeout (10 s*). A block cannot be started from inside a block |
| D8 | The health answer uses a database check made in the background |

```
revision(id uuid primary key, version bigint not null, gone text, gone_at timestamptz)
         -- gone: null, 'deleted' or 'lost'
domain_state(domain text primary key, epoch bigint not null)
outbox(seq bigserial primary key, subject text, headers jsonb, body jsonb, created_at timestamptz)
copy_<domain>(id uuid primary key, epoch bigint, version bigint, gone boolean, data jsonb)
         -- in a change reader
```

```sql
-- create: one row inserted means created; none means the id exists
INSERT INTO revision (id, version) VALUES ($1, 1) ON CONFLICT (id) DO NOTHING;

-- change: zero rows means conflict
UPDATE revision SET version = version + 1
 WHERE id = $1 AND version = $2 AND gone IS NULL;

-- delete: zero rows means conflict, or already deleted
UPDATE revision SET version = version + 1, gone = 'deleted', gone_at = now()
 WHERE id = $1 AND version = $2 AND gone IS NULL;

-- a change reader's store; a "gone" marker is stored the same way
INSERT INTO copy_people (id, epoch, version, gone, data) VALUES ($1, $2, $3, false, $4)
ON CONFLICT (id) DO UPDATE
   SET epoch = EXCLUDED.epoch, version = EXCLUDED.version,
       gone = EXCLUDED.gone, data = EXCLUDED.data
 WHERE (copy_people.epoch, copy_people.version) < (EXCLUDED.epoch, EXCLUDED.version);
```

A command's `expected_revision` must also name the domain's current epoch, or it is a `conflict`.

```kotlin
interface Database {
    suspend fun <T> write(block: (Tx) -> T): T   // SERIALIZABLE; run again on 40001 and 40P01
    suspend fun <T> read(block: (Tx) -> T): T    // one snapshot, read only
}
```

The library gives a Postgres implementation: these tables, the revision statements as functions,
the outbox and its relay, and `reconcile`. Because the library owns the revision table,
`reconcile` needs nothing from the app. An app on another store would have to give the same
behaviour.
