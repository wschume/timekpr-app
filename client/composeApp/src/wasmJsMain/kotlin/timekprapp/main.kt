package timekprapp

import androidx.compose.ui.window.ComposeViewport
import io.ktor.client.HttpClient
import io.ktor.client.engine.js.Js
import kotlinx.browser.document
import kotlinx.browser.localStorage
import kotlinx.browser.window

fun main() {
    ComposeViewport(document.body!!) { App() }
}

actual fun httpClient(): HttpClient = HttpClient(Js)

actual class TokenStore {
    actual fun save(token: String) {
        localStorage.setItem("timekpr_token", token)
    }

    actual fun load(): String? = localStorage.getItem("timekpr_token")

    actual fun clear() {
        localStorage.removeItem("timekpr_token")
    }
}

actual fun openUri(uri: String) {
    window.open(uri, "_blank")
}
