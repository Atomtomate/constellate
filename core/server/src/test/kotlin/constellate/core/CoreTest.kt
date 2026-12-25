package constellate.core

import com.atlassian.oai.validator.OpenApiInteractionValidator
import com.atlassian.oai.validator.model.Request
import com.atlassian.oai.validator.model.SimpleRequest
import com.atlassian.oai.validator.model.SimpleResponse
import io.ktor.client.request.HttpRequestBuilder
import io.ktor.client.request.get
import io.ktor.client.request.header
import io.ktor.client.request.post
import io.ktor.client.statement.HttpResponse
import io.ktor.client.statement.bodyAsText
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpStatusCode
import io.ktor.server.testing.testApplication
import io.swagger.v3.parser.OpenAPIV3Parser
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

class CoreTest {
    private val contractFile = System.getProperty("constellate.contract")
    private val contract =
        OpenApiInteractionValidator.createForSpecificationUrl(contractFile).build()

    // Checks an answer as one to `GET /health`, the contract's one operation: a 200 against
    // `Health`, any other status against its default answer, the envelope. The answer's own
    // headers go with it, its content type among them.
    private suspend fun assertKeepsTheContract(response: HttpResponse) {
        val request = SimpleRequest.Builder(Request.Method.GET, "$BASE_PATH/health").build()
        val answer = SimpleResponse.Builder.status(response.status.value)
            .withBody(response.bodyAsText())
        response.headers.forEach { name, values -> answer.withHeader(name, values) }
        val report = contract.validate(request, answer.build())
        assertTrue(!report.hasErrors(), report.messages.joinToString("\n"))
    }

    private suspend fun errorCode(response: HttpResponse): String {
        val error = Json.parseToJsonElement(response.bodyAsText()).jsonObject["error"]!!.jsonObject
        return error["code"]!!.jsonPrimitive.content
    }

    @Test
    fun `health answers ok, as the contract says`() = testApplication {
        application { core() }
        val response = client.get("$BASE_PATH/health")
        assertEquals(HttpStatusCode.OK, response.status)
        assertKeepsTheContract(response)
    }

    @Test
    fun `an unknown path answers the contract's envelope with not_found`() = testApplication {
        application { core() }
        val response = client.get("$BASE_PATH/nothing-here")
        assertEquals(HttpStatusCode.NotFound, response.status)
        assertKeepsTheContract(response)
        assertEquals("not_found", errorCode(response))
    }

    @Test
    fun `a wrong method answers invalid_request with its own status`() = testApplication {
        application { core() }
        val response = client.post("$BASE_PATH/health")
        assertEquals(HttpStatusCode.MethodNotAllowed, response.status)
        assertKeepsTheContract(response)
        assertEquals("invalid_request", errorCode(response))
    }

    @Test
    fun `a caller that accepts only HTML gets the envelope in JSON`() = testApplication {
        application { core() }
        val html: HttpRequestBuilder.() -> Unit = { header(HttpHeaders.Accept, "text/html") }
        val missing = client.get("$BASE_PATH/nothing-here", html)
        assertEquals(HttpStatusCode.NotFound, missing.status)
        assertKeepsTheContract(missing)
        val health = client.get("$BASE_PATH/health", html)
        assertEquals(HttpStatusCode.NotAcceptable, health.status)
        assertKeepsTheContract(health)
        assertEquals("invalid_request", errorCode(health))
    }

    @Test
    fun `the error codes are the contract's`() {
        val envelope = OpenAPIV3Parser().read(contractFile).components.schemas.getValue("ErrorBody")
        val contractCodes = envelope.properties.getValue("error").properties.getValue("code").enum
        val serverCodes = ErrorCode.serializer().descriptor.let { codes ->
            (0 until codes.elementsCount).map(codes::getElementName)
        }
        assertEquals(contractCodes.map(Any::toString), serverCodes)
    }

    @Test
    fun `every response carries a request id minted here, never the caller's`() = testApplication {
        application { core() }
        val response = client.get("$BASE_PATH/health") { header(HttpHeaders.XRequestId, "mine") }
        val id = response.headers[HttpHeaders.XRequestId]
        assertTrue(!id.isNullOrBlank())
        assertNotEquals("mine", id)
        val missing = client.get("$BASE_PATH/nothing-here")
        assertTrue(!missing.headers[HttpHeaders.XRequestId].isNullOrBlank())
    }
}
