package timekprapp

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import kotlinx.coroutines.launch
import timekprapp.api.ApiException
import timekprapp.api.TimekprApi
import timekprapp.api.TokenStore
import timekprapp.api.UserStatus
import timekprapp.api.UserSummary
import timekprapp.ui.LoginScreen
import timekprapp.ui.UserDetailScreen
import timekprapp.ui.UserListScreen

private sealed interface Screen {
    data object Login : Screen
    data object UserList : Screen
    data class UserDetail(val username: String) : Screen
}

/** Simple state holder — no navigation library, three screens. */
private class AppState {
    var screen by mutableStateOf<Screen>(Screen.Login)
    var users by mutableStateOf<List<UserSummary>>(emptyList())
    var selected by mutableStateOf<UserStatus?>(null)
    var error by mutableStateOf<String?>(null)
    var busy by mutableStateOf(false)

    val api = TimekprApi()
    val tokenStore = TokenStore()

    suspend fun login(password: String) {
        busy = true; error = null
        try {
            api.login(password)
            tokenStore.save(api.token!!)
            refreshUsers()
            screen = Screen.UserList
        } catch (e: ApiException) {
            error = if (e.statusCode == 401) "Wrong password" else "Login failed (HTTP ${e.statusCode})"
        } catch (e: Exception) {
            error = "Cannot reach wobbly: ${e.message}"
        } finally {
            busy = false
        }
    }

    suspend fun refreshUsers() {
        busy = true; error = null
        try {
            users = api.getUsers()
        } catch (e: Exception) {
            error = "Refresh failed: ${e.message}"
        } finally {
            busy = false
        }
    }

    suspend fun openUser(username: String) {
        busy = true; error = null
        try {
            selected = api.getUser(username)
            screen = Screen.UserDetail(username)
        } catch (e: Exception) {
            error = "Load failed: ${e.message}"
        } finally {
            busy = false
        }
    }

    suspend fun adjustTime(deltaSeconds: Int) {
        val username = (screen as? Screen.UserDetail)?.username ?: return
        busy = true; error = null
        try {
            selected = api.adjustTimeLeft(username, deltaSeconds = deltaSeconds)
        } catch (e: Exception) {
            error = "Change failed: ${e.message}"
        } finally {
            busy = false
        }
    }

    suspend fun adjustPlaytime(deltaSeconds: Int) {
        val username = (screen as? Screen.UserDetail)?.username ?: return
        busy = true; error = null
        try {
            selected = api.adjustPlaytimeLeft(username, deltaSeconds = deltaSeconds)
        } catch (e: Exception) {
            error = "Change failed: ${e.message}"
        } finally {
            busy = false
        }
    }
}

@Composable
fun App() {
    var darkTheme by remember { mutableStateOf(isSystemInDarkTheme()) }
    val statusColors = if (darkTheme) DarkStatusColors else LightStatusColors
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme
    val state = remember { AppState() }
    val scope = rememberCoroutineScope()

    // Restore a stored session token on start.
    LaunchedEffect(Unit) {
        state.tokenStore.load()?.let { token ->
            state.api.token = token
            scope.launch {
                state.refreshUsers()
                if (state.error == null) state.screen = Screen.UserList
            }
        }
    }

    CompositionLocalProvider(LocalStatusColors provides statusColors) {
        MaterialTheme(colorScheme = colorScheme) {
            val toggleTheme = { darkTheme = !darkTheme }
            when (val screen = state.screen) {
                Screen.Login -> LoginScreen(
                    isDark = darkTheme,
                    onToggleTheme = toggleTheme,
                    error = state.error,
                    busy = state.busy,
                    onLogin = { password -> scope.launch { state.login(password) } },
                )
                Screen.UserList -> UserListScreen(
                    isDark = darkTheme,
                    onToggleTheme = toggleTheme,
                    users = state.users,
                    busy = state.busy,
                    error = state.error,
                    onRefresh = { scope.launch { state.refreshUsers() } },
                    onUserClick = { username -> scope.launch { state.openUser(username) } },
                )
                is Screen.UserDetail -> UserDetailScreen(
                    isDark = darkTheme,
                    onToggleTheme = toggleTheme,
                    status = state.selected,
                    busy = state.busy,
                    error = state.error,
                    onBack = { state.screen = Screen.UserList },
                    onAdjustTime = { delta -> scope.launch { state.adjustTime(delta) } },
                    onAdjustPlaytime = { delta -> scope.launch { state.adjustPlaytime(delta) } },
                )
            }
        }
    }
}
