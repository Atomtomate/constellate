# How the shared design changes

The design is worked out while the apps are built, so an app will regularly find that something
shared has to be different. This page is how that reaches the others (the owner, 2026-12-27).

## The way of a change

```
 a project finds: something shared must be different
    │ 1  it proposes the change here: a pull request or an issue
    │    saying what was found, what should change, whom it touches
    ▼
 this repository's coordinator sizes it
    │ 2  the owner decides, if other projects must act
    ▼
 the design page is changed, and a row is added below
    │ 3  who is affected comes from the ROLE.md files
    ▼
 each affected project adapts, then raises its "Follows" line
    │ 4  its pull request tells this repository's coordinator,
    │    who fills in "Followed by" and closes the row at the last one
    ▼
 done
```

| Size | Example | Who decides | The others |
|---|---|---|---|
| Local | A project stores something differently | The project | Nothing; no row |
| Addition | A new optional field in a message | This repository's coordinator | Nothing now; they see the row |
| Change | The broker orders messages differently | The owner, with a recommendation | Each affected project follows |

## Rules

| Rule | Why |
|---|---|
| The project that found it may try the change in its own code first, marked as a trial | Finding out does not wait for approval, and a tried idea is a better proposal |
| No other project builds on a trial | One experiment does not spread by accident |
| A session compares its project's "Follows" line with the list when it starts | It catches up even when a message was missed |
| A project raises "Follows" once its documents agree with the change. What can only be built later goes into its own plan | A row closes, even when the building waits for something else |
| Once projects are running, the old behaviour stays until the row closes | They can follow one at a time |
| Several small changes may share one row | The owner is not asked every day |
| A change that contradicts an ADR revises that ADR in the same pull request | The reasons stay true |

The comparison is made by hand for now. A check at the start of a session can come once the list is
in use.

## The changes

| # | Date | What changed, and why | Affects | What they do | Followed by |
|---|---|---|---|---|---|
| 1 | 2026-12-27 | The general design replaces parts of ADR-0006: every project can run alone, they cooperate over a broker, and no part has to answer HTTP ([ADR-0007](../adr/0007-separate-apps-over-a-broker.md)) | Events, Music, Contacts | Where they name ADR-0006 as binding, point to the general design and to ADR-0007's table: what the table marks as staying still binds, such as one language per deployable and the calendar feed only under an unguessable token. Add the missing sections to `ROLE.md`. A service already built over HTTP stays as it is | Music, Events (2026-12-27) |
| 2 | 2026-12-27 | On the owner's server each app that uses Postgres runs one of its own, instead of one server for all, so that it can be started, updated and restored alone ([ADR-0007](../adr/0007-separate-apps-over-a-broker.md#decision), point 4) | Events, Music, Contacts | Plan the setup on the server with a Postgres of their own, then raise "Follows" to 2. Nothing changes for development | Events, Music (2026-12-27) |
| 3 | 2026-12-27 | Ids come from the knowledge base, which keeps the list of things and is also the collector and the place of the owner's collection. A question about an id goes to all connected apps. An app's own id never changes; the permanent one is kept beside it, and without one the app goes on with its own ([the general design](general.md), decisions 15 to 17) | Events, Music, Contacts, the framework | For things others may point to: keep the permanent id in a field of its own that may be empty, list the things that wait for one, and ask the knowledge base at the start or on a request to sync. Built once the knowledge base exists. The owner's collection, with their rating, note and themes for its entries, is the knowledge base's; a note on an app's own thing, such as an event or a contact, stays in that app | Events, Music, the framework (2026-12-27) |
| 4 | 2026-12-27 | An app takes the app framework in as a submodule pinned to a commit, and moves to a newer version when it chooses. The framework's first shared code is the contract for importers, before the broker code ([the app framework](app-framework.md#how-binding-it-is)) | Music, Events, Contacts, the knowledge base | Music: take it in this way for its importers. The others: the same, once they first use the framework | The knowledge base, Music (2026-12-27) |
