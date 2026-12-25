# `core/` — the core program

Kotlin on the JVM, served by Ktor (the owner's choice of 2026-12-25), built with Gradle
(ADR-0006). Read the root `CLAUDE.md` first; this covers only what is specific to the core.

## Running it

Everything runs from `core/` through the wrapper, with a JDK 21 on the machine.

```bash
./gradlew test                        # the tests, the contract check among them
./gradlew :server:run                 # the core on 8080: http://127.0.0.1:8080/core/health
docker compose -f ../infra/stack/compose.yaml up -d --build   # front door and core
../infra/stack/check.sh               # through the front door: health answers, nothing else
```

Settings are environment variables: `CONSTELLATE_CORE_PORT` (default 8080) and
`CONSTELLATE_LOG_LEVEL` (default `INFO`).

## The contract comes first

`openapi.yaml` is the core's contract, written by hand and committed; every client is generated
from it. A change to what the core answers changes this file in the same commit, and
`CoreTest` validates the server's answers against it, so a server that drifts from the file fails
the build (`.github/workflows/core.yml`, and the `core` area of `scripts/gates.py`). A new endpoint
gets a test that runs its answer through that validation.

## Conventions

Those of `docs/03-architecture.md` (Conventions), as they apply to every service:

- **The base path is `/core`** (`BASE_PATH`), and the contract's `servers` entry names it; the
  front door passes it through unstripped.
- **One error envelope**, `{"error": {"code", "message"}}`, with the codes a closed enum in both
  `Errors.kt` and the contract. A status the codes do not name travels as `invalid_request` with
  that status; an unexpected exception is a 500 with a fixed message.
- **`X-Request-ID`** on every response, minted here, never read from the request, and on every log
  line the request writes.

## How the code is laid out

`server/` is the Ktor program. `Application.core()` in `Main.kt` is the whole program as one
module, so a test runs exactly what the process runs. Each concern is a file of plain functions
installed by that module: `Health.kt`, `Errors.kt`. Parts are wired with plain constructors and
function arguments; a dependency-injection library comes only when a module needs one.

Inside each part the pattern is ports and adapters: the rules in the middle know nothing of HTTP
or a database, and the Ktor routes and, later, the database access are adapters around them.
Topics join as Gradle modules of their own; the build will refuse an import from one topic into
another, or into the core's insides, once the first topic arrives (ADR-0006, decision 9).

## Style

Every public declaration carries a KDoc comment, saying what and why (the root `CLAUDE.md`, Style).
No linter enforces it yet; review does. Tests are exempt: a test's name is its documentation, and
names are sentences in backticks.
