package timekprapp.api

import io.ktor.client.HttpClient
import io.ktor.client.call.body
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.request.HttpRequestBuilder
import io.ktor.client.request.get
import io.ktor.client.request.header
import io.ktor.client.request.post
import io.ktor.client.request.setBody
import io.ktor.http.ContentType
import io.ktor.http.contentType
import io.ktor.serialization.kotlinx.json.json
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** Single machine, LAN only — fixed server URL. */
const val SERVER_URL = "https://wobbly"

@Serializable
data class LoginRequest(val password: String)

@Serializable
data class LoginResponse(val token: String, val expires_in: Int)

@Serializable
data class UserSummary(
    val username: String,
    val display_name: String,
    val logged_in: Boolean,
    val time_left_seconds: Int?,
    val playtime_left_seconds: Int?,
    val daily_limit_seconds: Int?,
)

@Serializable
data class UserStatus(
    val username: String,
    val display_name: String,
    val logged_in: Boolean,
    val time_left_seconds: Int?,
    val playtime_left_seconds: Int?,
    val daily_limit_seconds: Int?,
    val playtime_enabled: Boolean,
    val playtime_limit_seconds: Int?,
    val limits_per_weekdays: List<Int>,
    val playtime_limits_per_weekdays: List<Int>,
    val allowed_weekdays: List<Int>,
    val lockout_type: String?,
)

@Serializable
data class TimeAdjustRequest(
    val delta_seconds: Int? = null,
    val value_seconds: Int? = null,
)

class ApiException(message: String, val statusCode: Int) : Exception(message)

/** REST client for the timekpr-api server (see server/README.md for the contract). */
class TimekprApi(private val baseUrl: String = SERVER_URL) {

    private val client = httpClient().config {
        install(ContentNegotiation) {
            json(Json { ignoreUnknownKeys = true })
        }
    }

    var token: String? = null

    private fun HttpRequestBuilder.auth() {
        token?.let { header("Authorization", "Bearer $it") }
    }

    private fun check(status: Int) {
        if (status !in 200..299) throw ApiException("HTTP $status", status)
    }

    suspend fun login(password: String): LoginResponse {
        val response = client.post("$baseUrl/api/v1/auth/login") {
            contentType(ContentType.Application.Json)
            setBody(LoginRequest(password))
        }
        check(response.status.value)
        return response.body<LoginResponse>().also { token = it.token }
    }

    suspend fun getUsers(): List<UserSummary> {
        val response = client.get("$baseUrl/api/v1/users") { auth() }
        check(response.status.value)
        return response.body()
    }

    suspend fun getUser(username: String): UserStatus {
        val response = client.get("$baseUrl/api/v1/users/$username") { auth() }
        check(response.status.value)
        return response.body()
    }

    suspend fun adjustTimeLeft(username: String, deltaSeconds: Int? = null, valueSeconds: Int? = null): UserStatus =
        adjust("$baseUrl/api/v1/users/$username/time-left", deltaSeconds, valueSeconds)

    suspend fun adjustPlaytimeLeft(username: String, deltaSeconds: Int? = null, valueSeconds: Int? = null): UserStatus =
        adjust("$baseUrl/api/v1/users/$username/playtime-left", deltaSeconds, valueSeconds)

    private suspend fun adjust(url: String, deltaSeconds: Int?, valueSeconds: Int?): UserStatus {
        val response = client.post(url) {
            auth()
            contentType(ContentType.Application.Json)
            setBody(TimeAdjustRequest(delta_seconds = deltaSeconds, value_seconds = valueSeconds))
        }
        check(response.status.value)
        return response.body()
    }
}

/** Platform HTTP engine: OkHttp (Android) / Js (wasmJs). */
expect fun httpClient(): HttpClient

/** Platform token persistence: SharedPreferences (Android) / localStorage (wasmJs). */
expect class TokenStore() {
    fun save(token: String)
    fun load(): String?
    fun clear()
}

/** Open an external URI (used by the BuyMeACoffee title-bar button). */
expect fun openUri(uri: String)
