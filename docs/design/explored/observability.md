# Observability: explored detail

Layer 3, 2026-12-27. One worked-out variant, produced under review. It is not the design, and
nothing in it binds. Up: [observability](../observability.md).

Numbers marked * are guesses.

## The one answer

The observability application is for all the owner's applications; which project builds it is
open. In it Constellate is one entry. Constellate builds only what that application reads. An app
running alone is observed by that application directly.

| Term | Definition |
|---|---|
| Part | The broker, the core, or an app the core's settings list as expected |
| Status | `ok`, `degraded` or `down` |

**The one endpoint**: `GET /core/health/system`, served inside the stack's network only.

```json
{"app": "constellate", "status": "degraded", "checked_at": "2026-12-27T10:00:05Z",
 "parts": [
   {"name": "broker", "status": "ok"},
   {"name": "core", "status": "ok"},
   {"name": "contacts", "status": "ok", "outbox_oldest_s": 0},
   {"name": "calendar", "status": "degraded", "reason": "consumer CHANGED_PEOPLE stuck"}]}
```

| Constellate's status | When |
|---|---|
| `down` | The broker's health check fails, or this endpoint does not answer. It means the connection between apps is down; each app may still work alone |
| `degraded` | An expected app does not answer within 2 s*; or its oldest outbox row is older than 60 s*; or one of its consumers has events waiting or unacknowledged and its acknowledged position has not moved for 60 s* |
| `ok` | Otherwise |

The core asks all apps at once and reads each consumer's state from the broker.

| Signal | Source | In the first version |
|---|---|---|
| A part's health | `h.<app>.v1`; the broker's health and JetStream endpoints, read by the core | Yes |
| Logs | One JSON object per line: `time`, `level`, `service`, `request_id`, `msg` | Yes |
| Figures and traces | The request id is the join key; the format stays open, as in the accepted record | No |

The public `GET /core/health` stays as it is.
