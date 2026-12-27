# The design

What every project of Constellate shares, in layers. Start with [the general design](general.md).

| File | Holds | Binds |
|---|---|---|
| [`general.md`](general.md) | The owner's decisions for the whole, and the principles read from them | The decisions |
| [`changes.md`](changes.md) | How a change to the shared design reaches every project, and the numbered list | Yes |
| [`exchange.md`](exchange.md), [`app-framework.md`](app-framework.md), [`hub.md`](hub.md), [`observability.md`](observability.md) | Ideas, traps and open questions of one part | Rows marked as the owner's |
| [`apps.md`](apps.md) | Which projects there are, and notes for those still to be designed | Rows marked as the owner's |
| Each project's own `ROLE.md` and decisions | What it holds, offers, uses and must read | That project |
| [`explored/`](explored/exchange.md) | One worked-out variant per part, kept as a source of ideas | No |

## Where a decision is written

Each once, at the highest place it affects.

| It affects | Written in |
|---|---|
| One project | That project's own list of decisions |
| Who holds what | `ROLE.md` of both projects |
| What two projects exchange | The message spec, here once the first one exists, since apps in other languages need it too |
| Every project | [`general.md`](general.md), with a row in [`changes.md`](changes.md) |
| Something personal of the owner's | No public repository |

What a project needs on the owner's server or PC, it asks of one session for all of them,
"Operations: server and PC" (the owner, 2026-12-27).

## What a project's `ROLE.md` says

| Section | Answers |
|---|---|
| Holds | Which things are this project's |
| Leaves to others | What a reader might expect here, and whose it is |
| Offers | What other projects may ask it for, or hear from it |
| Uses | What it needs from which project |
| Must read | Which pages of this folder apply to it |
| Follows | "Follows the shared design up to change N" |
| Open | What is not settled |

It links here and copies nothing. Its `CLAUDE.md` names it, so every session reads it.
