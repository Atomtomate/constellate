# Architecture Decision Records

One decision per file. Never delete one — supersede it, or mark it parked, and link both.

## Accepted

Decisions actually made.

| # | Decision |
|---|----------|
| [0001](0001-adopt-the-shared-agent-fleet.md) | The shared agent fleet is consumed as a submodule, with a project overlay |
| [0003](0003-the-ingestion-seam.md) | The ingestion seam: one event per play, resolved from kept observations |
| [0004](0004-sign-in-stored-sessions.md) | Sign-in: one owner password, and stored sessions that can be revoked |
| [0007](0007-separate-apps-over-a-broker.md) | Separate apps that cooperate over a broker |

## Proposed

Leanings to argue with; they are not settled.

*(none)*

## Superseded

Kept for the reasoning; the decision moved on.

| # | Decision |
|---|----------|
| [0002](0002-the-stack.md) | The stack: the sibling project's, with the poller as a scheduled command; superseded by 0006 |
| [0006](0006-a-core-with-topic-services.md) | A core with topic services, and a language per part; superseded by 0007, whose table says which points still hold |

## Parked

Deferred entirely; kept for the research in them.

*(none)*

---

[0000-template.md](0000-template.md) is the template.
