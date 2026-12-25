# The skeleton: plan

*2026-12-25. The first piece of [the slice](shape.md#the-first-slice), for one review pass before
its code is pushed. The code was drafted before the plan was asked for; it changes with what the
pass finds.*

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
| `core/server/.../CoreTest.kt` | Four tests, below |
| `core/Dockerfile` | Built with the wrapper, run on a JRE |
| `infra/stack/compose.yaml`, `Caddyfile` | The front door and the core; Caddy passes only `GET /core/health` |
| `infra/stack/check.sh` | The outside check: health answers; four other requests are refused, one of which the core itself would answer 405 |
| `.github/workflows/core.yml`, `scripts/gates.py` | The `core` area: the tests, the container, the outside check |

**Names and their docstrings**

| Name | Docstring |
|---|---|
| `BASE_PATH` | Where the core's routes live; the front door passes it through unstripped. |
| `main()` | Starts the core on `CONSTELLATE_CORE_PORT`, 8080 when unset. |
| `Application.core()` | The whole core as one Ktor module, so a test runs what the process runs. |
| `Health`, `Route.health()` | The answer of `GET /health`: the process is up. |
| `ErrorCode` | The closed set of error codes, an enum in the contract too. |
| `ErrorDetail`, `ErrorBody` | What an error says; the one shape every error leaves in. |
| `installErrorEnvelope()` | Every failure as the envelope: 404 `not_found`, a wrong method `invalid_request`, an unexpected one 500 `internal_error` with a fixed message. |

**Tests**, each failing for its own reason: health answers what the contract says (the contract
validated by Atlassian's OpenAPI validator, the one new test dependency, since Ktor has none); an
unknown path answers `not_found`; a wrong method answers `invalid_request` with 405; the request id
is minted, never the caller's.

**What it does not build**: a database, metrics, a dependency-injection library, a module per
topic or the check between topics (with the first topic), addresses and links (the next piece),
sign-in, a broker, anything on the server.

**Dependencies.** Ktor's server, Netty, content negotiation with kotlinx.serialization, status
pages, call id and call logging; logback; for tests Ktor's test host, kotlin-test and the validator.

**Size and time**, measured on the draft: 117 lines of Kotlin, 75 of tests, 57 of contract, about
120 of build, container and stack files; the tests run in under a second, the build in about 7 s
warm. The plan's figure was 150 + 100.

**Cost to the project's checks**: a `core` area in `scripts/gates.py` and `core.yml`, reviewed like
product code. Building the container here fails on this machine's proxy; CI builds it.
