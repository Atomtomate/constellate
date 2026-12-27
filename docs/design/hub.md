# The hub and the interfaces: ideas

Layer 2, 2026-12-27. Ideas and open questions. Nothing here binds until the hub is designed, except
rows marked as the owner's. Up: [the general design](general.md).

## What the general design asks of it

| Asked | From |
|---|---|
| An interface can be offered standalone, in the hub, and later on the phone | Decision 6 |
| How an interface reaches its own data is the app's choice | Decision 5 |
| The Share button belongs to the knowledge base, which is the collector | Decision 8 |
| The hub keeps running on the owner's PC | The owner, 2026-12-26 |
| The service on the server holds the one true copy; a program on the PC keeps a copy up to date and can only read while offline | The owner, 2026-12-26, for events and music |
| PC first | Decision 6 |

## Ideas so far

```
 ┌ hub ─────────────────────────────────────────────┐
 │ stage: surface, windows, pins                    │
 │ ┌ calendar's ─┐ ┌ knowledge ──┐ ┌ a card for a ┐ │
 │ │ interface   │ │ base        │ │ thing whose  │ │
 │ └─────────────┘ └─────────────┘ │ app is not   │ │
 │   apps never import the hub     │ docked       │ │
 └─────────────────────────────────┴──────────────┴─┘
```

| Idea | From | Standing |
|---|---|---|
| The hub is one more program. It shows docked apps' interfaces side by side; no app depends on it | The design session | Likely |
| An app docks by offering its interface as a library with an entry point per form (card, pane, full) | The design session; review | Likely |
| A thing whose app is not docked is shown as a generic card and opened in its own frontend | The design session | Likely |
| The three explored designs (desk, workspaces, relay) differ only in the stage | The design session | Likely |
| An interface split into logic and drawing, talking by state, intents and effects | The design session | Offered as a pattern, not required |
| Only the knowledge base's own Android app declares "receives shares" | Review | Likely |

## Traps found in review

| Trap | What goes wrong |
|---|---|
| The broker is only reachable inside the server's network | An interface on the PC cannot use it; it needs another way to its service |
| A one-program app on the PC | Its data lives on the PC, and it is unreachable to others while the PC is off |
| A shared picture loader | One app's credential is sent with another app's requests |
| Text from an app other people use | It must be drawn as plain text |

## Open questions

| Question | Note |
|---|---|
| How the hub gets one version of the parts its docked apps share | Each app pins its own version of [the app framework](app-framework.md) |
| How an interface on the PC reaches a service on the server | HTTP through the front door is the obvious candidate |
| How the owner's devices reach private parts at all | Open in ADR-0006, point 8; the owner leans to a private network |
| Which stage design, or a mix | The owner's design sessions |
| The phone | Later |
