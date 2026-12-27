# The exchange: explored detail

Layer 3, 2026-12-27. One worked-out variant, produced under review. It is not the design, and
nothing in it binds. Up: [the exchange](../exchange.md).

> The parts about revisions, epochs, tombstones and the outbox are the complicated answer to the
> traps listed in the note above. The owner's leaning is to settle order and races with the log's
> sequence numbers instead, which may replace much of this. An address here
> carries the kind of thing and is answered by one app; since change 3 ids come from the knowledge
> base, and a question about one goes to all apps. The role of "the core" is open.

Numbers marked * are guesses.

## Terms

| Term | Definition |
|---|---|
| App | A project that can run by itself: a service and, if it has any, its interfaces |
| Service | The part of an app that owns its data and rules and takes part in the exchange |
| Thing | A record a service owns that others may refer to. It has an `id` (UUIDv7) and a revision |
| Domain | A named set of things with exactly one owning service, for example `people`. The owner is fixed in the catalogue |
| Address | `constellate:<domain>/<id>` |
| Version | An integer per thing, plus one on every change and on deletion. It never repeats for an id |
| Epoch | An integer per domain, starting at 1, raised only by `reconcile` after a restore |
| Revision | The pair (epoch, version), compared epoch first |
| Tombstone | What an owner keeps of a deleted thing: id, revision, when, and a reason, `deleted` or `lost` |
| Exchange | The NATS server with JetStream, and the catalogue |
| Participant | A service connected to the exchange |
| Full participant | One that may ask others and may publish and read changes |
| Reply-only participant | One that only answers queries about its own domain |
| Query | A request that reads and changes nothing |
| Command | A request that changes the owner's data |
| Event | A record that one thing changed, stored in a stream |
| Stream | The stored events of one domain |
| Consumer | One reader's remembered position in a stream |
| Outbox | A table in a service's own database: events not yet confirmed by the exchange |
| Catalogue | The files that define every domain, subject and payload |
| Provisioning | The stack's set-up step that creates streams, consumers and permissions from the catalogue |

## Topology

| # | Requirement |
|---|---|
| T1 | An app takes part as one participant: its service |
| T2 | A service connects to the exchange only when configured with its address and a credential |
| T3 | Services exchange data only through the exchange. Bytes are the one exception (below) |
| T4 | A service starts and serves its own features with the exchange unconfigured or down. It connects in a background task and retries without limit |
| T5 | The broker is reachable only inside the stack's network |
| T6 | The core is a participant like any other. It owns the domain `links` |
| T7 | Streams, consumers and permissions are created only by provisioning. A participant never creates them |

## Subjects

```
query     q.<domain>.<name>.v<major>
command   c.<domain>.<name>.v<major>
event     e.<domain>.changed.v1.<id>
health    h.<app>.v1

<domain>, <name>, <app>   [a-z][a-z0-9-]*
<major>                   1, 2, ...
<id>                      the thing's UUID, lowercase
```

| # | Requirement |
|---|---|
| S1 | Every query, command and event names its domain. No message is addressed to "whoever answers" |
| S2 | A domain's owner subscribes to `q.<domain>.>` and `c.<domain>.>`, and to `h.<app>.v1`, in a queue group named after the app |
| S3 | A breaking change gets a new `v<major>`; the old subject stays until no catalogue entry uses it |

## Message format

Bodies are JSON in UTF-8, at most 512 KiB*.

| Header | Value |
|---|---|
| `X-Request-ID` | Minted by the participant where the work starts, copied to every message and log line that work causes. Never accepted from outside the exchange |
| `X-Sender` | The sending app's name. Informational only |
| `X-Hops` | `1` when sent from inside a query or command handler; otherwise `0` |

Reply body, exactly one of:

```json
{"ok": { }}
{"error": {"code": "conflict", "message": "...",
           "current_revision": {"epoch": 1, "version": 8}}}
```

| `code` | Means |
|---|---|
| `invalid_request` | The body does not match the catalogue |
| `conflict` | The expected revision is not the current one, or the id is taken. Carries `current_revision` |
| `hop_limit` | The request arrived with `X-Hops: 1` |
| `internal_error` | Anything else; a fixed message |

Who may ask what is enforced only by the broker (Permissions, below). A refused request looks like
"unreachable" to the requester and is logged at the sender.

## Outcomes at the requester

| Outcome | When | Shown to the interface as |
|---|---|---|
| ok | A reply with `ok` | There, Gone or Unknown, by the reply's `state` |
| error | A reply with `error` | Unreachable, and logged; `conflict` is shown as a conflict |
| unreachable | No subscriber, or no reply within the timeout | Unreachable |
| absent | The service has no exchange configured | Absent |

## Queries

| Property | Value |
|---|---|
| Transport | Request and reply, not stored |
| Timeout | 1 s* |
| Paging | Request: `cursor` (absent on the first page), `limit` (default 50, at most 200). Reply: `items`, `next_cursor` (null on the last page) |

| # | Requirement |
|---|---|
| Q1 | A handler answers from its own data and sends nothing while handling. A request with `X-Hops: 1` is refused with `hop_limit` |
| Q2 | A requester that needs several domains holds their names and asks each. If the answer must be complete (the calendar feed), one unreachable domain fails the whole |

**Standard queries**

| Subject | Answered by | Open to |
|---|---|---|
| `q.<domain>.describe.v1` | Every domain | Every full participant |
| `q.<domain>.get.v1` | Every domain that publishes changes | That domain's change readers |
| `h.<app>.v1` | Every participant | The core |

`describe`: a summary for a card.

```json
request  {"id": "0193e7a0-..."}
reply    {"ok": {"state": "there", "kind": "person", "title": "Odile", "lines": ["..."],
                 "revision": {"epoch": 1, "version": 7}, "picture": null}}
         {"ok": {"state": "gone", "since": "2026-12-27T10:00:00Z"}}
         {"ok": {"state": "unknown"}}
```

`get`: the thing in full, as its domain's schema defines `data`.

```json
request  {"id": "0193e7a0-..."}
reply    {"ok": {"state": "there", "revision": {"epoch": 1, "version": 7}, "data": { }}}
         {"ok": {"state": "gone", "revision": {"epoch": 1, "version": 8}}}
         {"ok": {"state": "unknown"}}
```

`h.<app>.v1`: the participant's own health.

```json
request  {}
reply    {"ok": {"app": "contacts", "status": "ok", "since": "2026-12-27T08:00:00Z",
                 "outbox_oldest_s": 0}}
```

`status` is `ok` when the service reaches its database and its relay is running, otherwise
`degraded`. `since` is the process's start. `outbox_oldest_s` is the age of the oldest outbox row.

A reply-only participant that keeps no tombstones answers `unknown` for a deleted thing and may
leave `revision` out. The dates a domain gives to the calendar are defined with the calendar.

## Commands

| Property | Value |
|---|---|
| Transport | Request and reply. Never stored and never queued |
| Timeout | 5 s* |
| Payload | Always the `id`. A change or a delete also carries `expected_revision` |

| Case | Reply |
|---|---|
| Create, the id was never used | `ok`, version 1 |
| Create, the id exists with the same content | `ok`, the current revision |
| Create, the id exists with other content | `conflict` |
| Create, a tombstone with reason `deleted` | `conflict` |
| Create, a tombstone with reason `lost` | `ok`; the version continues from the tombstone's |
| Change, `expected_revision` is current | `ok`, the new revision |
| Change or delete, `expected_revision` is not current | `conflict` |
| Delete (`c.<domain>.delete.v1`), `expected_revision` is current | `ok`; a tombstone with reason `deleted`, version plus one |
| Delete, already deleted | `ok` |

"The same content" means every field of the command equals the stored value.

| # | Requirement |
|---|---|
| C1 | The id exists before the first send. A background job derives it from the source's identity |
| C2 | A sender sends the command first and changes its own data after the reply |
| C3 | An unreachable command fails visibly and is repeated by the user or the job's next run. After a lost reply to a change, the repeat gets `conflict`; the sender fetches the thing again |

## Events and streams

A domain publishes events only if its catalogue file says `publishes_changes: true`. An app may
keep a copy of another domain's data only if it is listed as that domain's change reader;
otherwise it asks at the time of use.

**The event** (CloudEvents, JSON), sent with header `Nats-Msg-Id` equal to its `id`:

```json
{"specversion": "1.0", "id": "0193e7b1-...", "source": "constellate:people",
 "type": "constellate.people.changed.v1", "subject": "0193e7a0-...",
 "time": "2026-12-27T10:00:00Z",
 "data": {"epoch": 1, "version": 7, "change": "updated"}}
```

`change` is `created`, `updated` or `deleted`. An event never carries the thing's data.

**The stream**, one per publishing domain, created by provisioning

| Setting | Value |
|---|---|
| Name | `CHANGED_<DOMAIN>` |
| Subjects | `e.<domain>.changed.v1.*` |
| Storage | File |
| Retention | Limits |
| Messages kept per subject | 1: the latest change of each thing, without an age limit |
| Discard | Old |
| Duplicate window | 2 minutes |
| Everything else | The server's defaults |

Reading a stream from its start therefore lists every thing the domain has or had.

**The consumer**, one per change reader and stream, created by provisioning

| Setting | Value |
|---|---|
| Kind | Durable, pull |
| Name | The reading app's name |
| Starts at | The first message |
| Acknowledgement | Explicit |
| Unacknowledged at once | At most 1, so a reader handles one event at a time |
| Redelivery | After 30 s, then 2 min, then every 10 min*, without a limit |

**The publisher**

```
outbox(seq bigserial primary key, subject text, headers jsonb, body jsonb,
       created_at timestamptz)
```

| # | Requirement |
|---|---|
| E1 | The service inserts the event into its outbox in the same database transaction as the change |
| E2 | A relay publishes rows in `seq` order, waits for the stream's confirmation, then deletes the row |
| E3 | A repeated publish is harmless: within two minutes the server drops it, and later the reader's step 2 ignores it |

**The reader**, for each event

| Step | Action |
|---|---|
| 1 | Ask the owner `get` for the event's id |
| 2 | `there` with a revision at or above the event's: store the data only if that revision is greater than the copy's, as one atomic step. `gone` or `unknown`: store a "gone" marker the same way |
| 3 | Acknowledge |
| 4 | If the owner is unreachable, answers an error, or answers a revision below the event's: do nothing. The server redelivers after the delay |

**What this guarantees**

| Guarantee | By |
|---|---|
| A committed change is never lost before publishing | E1 |
| A reader that was down receives what it missed when it reconnects | The durable consumer |
| A new reader receives a complete listing | "Starts at the first message", one message kept per thing |
| Repeats, reordering and two workers cannot store old data over new | Step 2's comparison of revisions |
| A reader stuck on one thing is visible | One event at a time, and the health check |
| The broker holds nothing that cannot be rebuilt | Events carry no data; recovery below |

**Recovery**

| Situation | Action |
|---|---|
| The broker's storage is lost | Provisioning recreates streams and consumers. Every owner runs `reconcile`. Every reader is reset |
| An owner's database is restored from a backup | The owner runs `reconcile --after-restore` |
| A reader's database is restored from a backup | The reader is reset |
| A domain is retired | Its catalogue file says `retired: true`. Provisioning removes its stream and consumers; its readers drop their copies; its addresses show as Gone without asking |
| A domain changes owner | Not supported |

| Action | What it does |
|---|---|
| `reconcile` | Publishes the current revision of every thing and of every tombstone |
| `reconcile --after-restore` | Sets the epoch to the highest found in the stream or the database, plus one. Writes a tombstone with reason `lost` for every id the stream has and the database lacks. Then publishes everything |
| Reset a reader | Provisioning deletes the reader's consumer, the reader drops its copies, provisioning recreates the consumer, and the reader replays from the start |

## Bytes

Pictures and files never travel over the exchange. A message carries a reference:

```json
{"domain": "people", "token": "...", "expires": "2026-12-27T11:00:00Z",
 "media_type": "image/png", "size": 48211}
```

| # | Requirement |
|---|---|
| B1 | The owning service signs the token, valid for one hour*, and serves the bytes at `<front door>/<app's base path>/bytes/<token>`. This is the only place HTTP is required, and only of a service that hands out bytes |
| B2 | Whoever fetches builds the URL from its own settings for that domain. No URL is taken from a message |

## The catalogue

One file per domain, in the Constellate repository, released as versioned files. A project in
another repository pins a release.

```yaml
domain: people
owner: contacts
publishes_changes: true
retired: false
queries:
  describe.v1:  {request: describe.request.json,  reply: describe.reply.json}
  get.v1:       {request: get.request.json,       reply: get.reply.json}
  birthdays.v1: {request: birthdays.request.json, reply: birthdays.reply.json}
commands: {}
asked_by: [calendar]     # may send this domain's queries and commands
read_by:  [calendar]     # keeps copies: gets a consumer and may send get
```

Payloads are JSON Schema files. Types in each language are written by hand. Receivers ignore
fields they do not know.

| Check | Runs | Fails when |
|---|---|---|
| Messages match | In each service's tests | A message it sends or accepts does not match its schema |
| Additions only | On every change to the catalogue | A field is removed, renamed or made required |
| Nothing lost | In each publishing service's tests | The service is stopped right after a commit and the event does not arrive |
| Conformance | Against the running stack, from outside | A catalogued subject has no subscriber; a standard query answers wrongly; a request with `X-Hops: 1` is not refused; a stream or consumer differs from the settings above |
| Not the framework | In the conformance run | A small participant written in Python without the framework fails any of the above |

## Permissions

Provisioning derives the broker's permissions from the catalogue.

| Participant | May send | May receive |
|---|---|---|
| Full participant | Queries and commands of domains that list it under `asked_by`; `describe` of every domain; `get` of domains that list it under `read_by`; events of its own domain | Queries and commands of its own domain; its health subject; its private reply prefix; the consumers of domains that list it under `read_by`; its own stream, for `reconcile` |
| Reply-only participant | Replies only | Queries of its own domain; its health subject |
| The core, in addition | Every app's health subject | |

| # | Requirement |
|---|---|
| P1 | Every participant has its own user and its own private reply prefix |
| P2 | Text from a reply-only participant is drawn as plain text |
| P3 | A link's private reason is sent only to the hub |

The permissions JetStream's own API needs are expected to be "fetch the next message" and
"acknowledge" for each consumer, and are confirmed in the first experiment.
