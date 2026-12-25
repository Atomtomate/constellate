# The skeleton: plan

*2026-12-25. The first piece of [the slice](shape.md#the-first-slice). The code was drafted before
the plan was asked for; plan and code had one review pass together, and this page says what they
are after it.*

**Kind.** A program, its first step: the core program of ADR-0006, which topics join later as
modules. The front door is configuration, and the outside check below a script.

**Done when.** On the development machine, `docker compose -f infra/stack/compose.yaml up` starts
the front door and the core; through the front door `GET /core/health` answers `{"status":"ok"}`,
and every other request, a `POST` to the health path and other `/core/...` paths included, answers
404 in the error envelope. A script asks those from outside the containers, in CI as well.

**Modules and files**

| Path | What |
|---|---|
| `core/settings.gradle.kts`, `build.gradle.kts`, `gradle/libs.versions.toml`, the wrapper | One Gradle build; one module, `server`; versions in one catalogue |
| `core/openapi.yaml` | The contract, written first: `GET /health`, the envelope, `X-Request-ID` |
| `core/server/.../Main.kt` | `BASE_PATH`, `main()`, `Application.core()` |
| `core/server/.../Health.kt` | `Health`, `Route.health()` |
| `core/server/.../Errors.kt` | `ErrorCode`, `ErrorDetail`, `ErrorBody`, `Application.installErrorEnvelope()` |
| `core/server/.../CoreTest.kt` | Six tests, below |
| `core/Dockerfile` | Built with the wrapper, run on a JRE |
| `infra/stack/compose.yaml`, `Caddyfile` | The front door and the core; Caddy passes only `GET /core/health` |
| `infra/stack/check.sh` | The outside check: health answers; four other requests are refused, one of which the core itself would answer 405 |
| `.github/workflows/core.yml`, `scripts/gates.py` | The `core` area: the tests, the container, the outside check; `gates.py` finds `./gradlew` in the area's folder, as `gradlew.bat` on Windows |

**Names and their docstrings**

| Name | Docstring |
|---|---|
| `BASE_PATH` | Where the core's routes live; the front door passes it through unstripped. |
| `main()` | Starts the core on `CONSTELLATE_CORE_PORT`, 8080 when unset. |
| `Application.core()` | The whole core as one Ktor module, so a test runs what the process runs. |
| `Health`, `Route.health()` | The answer of `GET /health`: the process is up. |
| `ErrorCode` | The closed set of error codes, an enum in the contract too. |
| `ErrorDetail`, `ErrorBody` | What an error says; the one shape every error leaves in. |
| `installErrorEnvelope()` | Every failure as the envelope: 404 `not_found`, a wrong method or a caller that accepts no JSON `invalid_request`, an unexpected one 500 `internal_error` with a fixed message. |
| `respondError` (private) | The envelope in JSON whatever `Accept` names: an error has no other form. |

**Tests**, each failing for its own reason. Every answer is checked against the contract by
Atlassian's OpenAPI validator, the one new test dependency since Ktor has none, with the answer's
own headers: as one to `GET /health`, whose default answer is the envelope. Health answers what the
contract says; an unknown path answers the envelope with `not_found`; a wrong method answers
`invalid_request` with 405; a caller that accepts only HTML gets the envelope in JSON, a 404 for an
unknown path and a 406 `invalid_request` for health; the error codes in `Errors.kt` are the
contract's enum; the request id is minted, never the caller's. Each was seen to fail: a renamed
`message`, an added code, health as plain text, the envelope left to content negotiation, and a 406
left unhandled each fail one of them.

**What it does not build**: a database, metrics, a dependency-injection library, a module per
topic or the check between topics (with the first topic), addresses and links (settled with the
first topic), sign-in, a broker, anything on the server.

**Dependencies.** Ktor's server, Netty, content negotiation with kotlinx.serialization, status
pages, call id and call logging; logback; for tests Ktor's test host, kotlin-test and the validator.

**Size.** `shape.md` gave the skeleton's row, core, front door, containers and health, about
150 + 100 lines. The program and its tests came to 133 lines of Kotlin and 106 of tests after
review. The estimate left out what the row needed besides them: the contract (69 lines) and 232
lines of build, container, stack, workflow, check and gate files, about 300 lines it missed. The
next piece's estimate counts them.

**Time, a deviation from `shape.md`.** `shape.md` said under 10 s, build included. The six tests
take under 2 s, and a warm `./gradlew test` about 6 s. A cold one, which CI always runs, took
36 s here and 55 s in CI with its downloads: about half a minute of a cold run goes to starting
Gradle's JVM and the Kotlin compiler, which a warm daemon has already done. The budget is therefore
under 10 s warm and under 60 s cold.

**Cost to the project's checks**: a `core` area in `scripts/gates.py` and `core.yml`, reviewed like
product code. Building the container here fails on this machine's proxy; CI builds it.
