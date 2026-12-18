package timekprapp

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import io.ktor.client.HttpClient
import io.ktor.client.engine.okhttp.OkHttp

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        initPlatform(this)
        setContent { App() }
    }
}

private lateinit var appContext: Context

fun initPlatform(context: Context) {
    appContext = context.applicationContext
}

actual fun httpClient(): HttpClient = HttpClient(OkHttp.create())

actual class TokenStore {
    private val prefs = appContext.getSharedPreferences("timekpr", Context.MODE_PRIVATE)

    actual fun save(token: String) {
        prefs.edit().putString("token", token).apply()
    }

    actual fun load(): String? = prefs.getString("token", null)

    actual fun clear() {
        prefs.edit().remove("token").apply()
    }
}

actual fun openUri(uri: String) {
    appContext.startActivity(
        Intent(Intent.ACTION_VIEW, Uri.parse(uri)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    )
}
