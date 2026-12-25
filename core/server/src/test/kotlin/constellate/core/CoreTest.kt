package constellate.core

import com.atlassian.oai.validator.OpenApiInteractionValidator
import com.atlassian.oai.validator.model.Request
import com.atlassian.oai.validator.model.SimpleRequest
import com.atlassian.oai.validator.model.SimpleResponse
import io.ktor.client.request.get
import io.ktor.client.request.header
import io.ktor.client.request.post
import io.ktor.client.statement.HttpResponse
import io.ktor.client.statement.bodyAsText
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpStatusCode
import io.ktor.server.testing.testApplication
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

class CoreTest {
    private val contract = OpenApiInteractionValidator
        .createForSpecificationUrl(System.getProperty("constellate.contract"))
        .build()

    private suspend fun answersTheContract(path: String, response: HttpResponse) {
        val request = SimpleRequest.Builder(Request.Method.GET, path).build()
        val answer = SimpleResponse.Builder.status(response.status.value)
            .withContentType("application/json")
            .withHeader(HttpHeaders.XRequestId, response.headers[HttpHeaders.XRequestId] ?: "")
            .withBody(response.bodyAsText())
            .build()
        val report = contract.validate(request, answer)
        assertTrue(!report.hasErrors(), report.messages.joinToString("\n"))
    }

    @Test
    fun `health answers ok, as the contract says`() = testApplication {
        application { core() }
        val response = client.get("$BASE_PATH/health")
        assertEquals(HttpStatusCode.OK, response.status)
        answersTheContract("$BASE_PATH/health", response)
    }

    @Test
    fun `an unknown path answers the envelope with not_found`() = testApplication {
        application { core() }
        val response = client.get("$BASE_PATH/nothing-here")
        assertEquals(HttpStatusCode.NotFound, response.status)
        val error = Json.parseToJsonElement(response.bodyAsText()).jsonObject["error"]!!.jsonObject
        assertEquals("not_found", error["code"]!!.jsonPrimitive.content)
    }

    @Test
    fun `a wrong method answers invalid_request with its own status`() = testApplication {
        application { core() }
        val response = client.post("$BASE_PATH/health")
        assertEquals(HttpStatusCode.MethodNotAllowed, response.status)
        val error = Json.parseToJsonElement(response.bodyAsText()).jsonObject["error"]!!.jsonObject
        assertEquals("invalid_request", error["code"]!!.jsonPrimitive.content)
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
