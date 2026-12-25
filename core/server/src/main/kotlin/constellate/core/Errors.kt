package constellate.core

import io.ktor.http.HttpStatusCode
import io.ktor.server.application.Application
import io.ktor.server.application.install
import io.ktor.server.application.log
import io.ktor.server.plugins.statuspages.StatusPages
import io.ktor.server.response.respond
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * The closed set of error codes, an enum in the contract so a generated client can switch on it.
 * A product code is added by the endpoint that needs it, here and in core/openapi.yaml.
 */
@Serializable
enum class ErrorCode {
    @SerialName("not_found") NOT_FOUND,
    @SerialName("invalid_request") INVALID_REQUEST,
    @SerialName("internal_error") INTERNAL_ERROR,
}

/** What an error says: its code and a sentence for a person. */
@Serializable
data class ErrorDetail(val code: ErrorCode, val message: String)

/** The one shape every error leaves in, `{"error": {...}}` (docs/03-architecture.md). */
@Serializable
data class ErrorBody(val error: ErrorDetail)

/**
 * Turns every failure into the envelope. A status the code set does not name, such as a wrong
 * method, travels as `invalid_request` with that status; an unexpected exception is a 500 with a
 * fixed message, so no stack detail reaches a client.
 */
fun Application.installErrorEnvelope() {
    install(StatusPages) {
        status(HttpStatusCode.NotFound) { call, status ->
            call.respond(status, ErrorBody(ErrorDetail(ErrorCode.NOT_FOUND, "Nothing is at this path.")))
        }
        status(HttpStatusCode.MethodNotAllowed) { call, status ->
            val detail = ErrorDetail(ErrorCode.INVALID_REQUEST, "This path does not take that method.")
            call.respond(status, ErrorBody(detail))
        }
        exception<Throwable> { call, cause ->
            call.application.log.error("Unhandled error", cause)
            val detail = ErrorDetail(ErrorCode.INTERNAL_ERROR, "Something went wrong on the server.")
            call.respond(HttpStatusCode.InternalServerError, ErrorBody(detail))
        }
    }
}
