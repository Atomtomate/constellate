# Observability: ideas

Layer 2, 2026-12-27. Ideas and open questions. Nothing here binds until this part is designed,
except rows marked as the owner's. Up: [the general design](general.md). Explored detail: [layer
3](explored/observability.md).

## What the general design asks of it

| Asked | From |
|---|---|
| The scaffolding is built alongside the exchange | Decision 11 |
| The observability application is a tool for all the owner's applications; Constellate is one entry in it, healthy or not | Decision 11 |

## Ideas so far

```
 each app: "how am I?" ─▶ Constellate: one answer ─▶ observability application
                                                      (all the owner's apps)
```

| Idea | From | Standing |
|---|---|---|
| Each connected app can say how it is, over the exchange | The design session | Likely |
| Constellate rolls those up into one answer with the parts named. Which part does the rolling up is open | The design session | Likely |
| An app running alone is observed by the observability application directly | Review | Likely |
| Every message carries an id that follows the work, written on every log line | The design session | Likely |
| Figures and traces | ADR-0006, point 11 | Left open there; left open here |

## Traps found in review

| Trap | What goes wrong |
|---|---|
| A reader stuck on one message | "Nothing waiting" looks healthy; ask whether it is moving |
| The broker or the core is down | Constellate reads as down though each app still works alone |
| Asking parts one after another | The answer comes too late; ask all at once |
| A health answer that needs the database | It fails exactly when it is needed |

## Open questions

| Question | Note |
|---|---|
| Which project builds the observability application | Its own project is the leaning |
| What "degraded" means, in numbers | After measuring |
| How it relates to the project overview's link to running services | |
