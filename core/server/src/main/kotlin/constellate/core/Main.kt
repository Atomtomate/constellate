package constellate.core

import io.ktor.http.HttpHeaders
import io.ktor.serialization.kotlinx.json.json
import io.ktor.server.application.Application
import io.ktor.server.application.install
import io.ktor.server.engine.embeddedServer
import io.ktor.server.netty.Netty
import io.ktor.server.plugins.callid.CallId
import io.ktor.server.plugins.callid.callIdMdc
import io.ktor.server.plugins.calllogging.CallLogging
import io.ktor.server.plugins.contentnegotiation.ContentNegotiation
import io.ktor.server.routing.route
import io.ktor.server.routing.routing
import java.util.UUID

/**
 * Where the core's routes live. The front door passes this prefix through unstripped, and the
 * contract's `servers` entry names it, so a path means the same from a browser, a test and the
 * front door (docs/03-architecture.md, Conventions).
 */
const val BASE_PATH = "/core"

/** Starts the core on the port `CONSTELLATE_CORE_PORT` names, 8080 when it names none. */
fun main() {
    val port = System.getenv("CONSTELLATE_CORE_PORT")?.toInt() ?: 8080
    embeddedServer(Netty, port = port, host = "0.0.0.0", module = Application::core).start(wait = true)
}

/**
 * The core program, as one Ktor module, so that a test runs exactly what the process runs.
 *
 * Every response carries an `X-Request-ID` minted here and never read from the request, and
 * every log line of that request names it.
 */
fun Application.core() {
    install(ContentNegotiation) { json() }
    install(CallId) {
        generate { UUID.randomUUID().toString() }
        replyToHeader(HttpHeaders.XRequestId)
    }
    install(CallLogging) { callIdMdc("request_id") }
    installErrorEnvelope()
    routing {
        route(BASE_PATH) {
            health()
        }
    }
}
