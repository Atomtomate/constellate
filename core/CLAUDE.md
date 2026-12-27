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

The base path, the error envelope and `X-Request-ID` are `docs/03-architecture.md`'s, under "The
system" and "Conventions"; the core's base path is `/core`.

## How the code is laid out

`server/` is the Ktor program. `Application.core()` in `Main.kt` is the whole program as one
module, so a test runs exactly what the process runs. Each concern is a file of plain functions
installed by that module: `Health.kt`, `Errors.kt`. Parts are wired with plain constructors and
function arguments; a dependency-injection library comes only when a module needs one.

Inside, the core keeps the pattern of `docs/03-architecture.md`, "Layers inside the API package",
by its own choice: no rule asks it of a part any more (ADR-0007). Topics no longer join here as
modules: each is an app in a repository of its own, and whether a core remains beside them is open
(ADR-0007).

## Style

Every public declaration carries a KDoc comment, saying what and why (the root `CLAUDE.md`, Style).
No linter enforces it yet; review does. Tests are exempt: a test's name is its documentation, and
names are sentences in backticks.
