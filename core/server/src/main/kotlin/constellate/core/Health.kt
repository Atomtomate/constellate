package constellate.core

import io.ktor.server.response.respond
import io.ktor.server.routing.Route
import io.ktor.server.routing.get
import kotlinx.serialization.Serializable

/** The answer of `GET /health`: the process is up. It touches nothing else. */
@Serializable
data class Health(val status: String)

/** `GET /health`, as the contract (core/openapi.yaml) describes it. */
fun Route.health() {
    get("/health") {
        call.respond(Health(status = "ok"))
    }
}
