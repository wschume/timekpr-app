package timekprapp.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import timekprapp.LocalStatusColors
import timekprapp.api.UserStatus
import timekprapp.api.UserSummary
import timekprapp.formatDuration
import timekprapp.statusColor

/** 1 · Login — shared by web + Android. */
@Composable
fun LoginScreen(
    isDark: Boolean,
    onToggleTheme: () -> Unit,
    error: String?,
    busy: Boolean,
    onLogin: (String) -> Unit,
) {
    Column(Modifier.fillMaxSize()) {
        AppTitleBar("Timekpr Remote", isDark, onToggleTheme)
        Column(
            Modifier.fillMaxSize().padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            Text("Timekpr Remote", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
            Text("wobbly · 192.168.0.33", color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(32.dp))
            var password by remember { mutableStateOf("") }
            OutlinedTextField(
                value = password,
                onValueChange = { password = it },
                label = { Text("Password") },
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            Spacer(Modifier.height(16.dp))
            Button(
                onClick = { onLogin(password) },
                enabled = !busy && password.isNotEmpty(),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(if (busy) "Logging in…" else "Log in")
            }
            if (error != null) {
                Spacer(Modifier.height(8.dp))
                ErrorText(error)
            }
        }
    }
}

/** 2 · User list — one card per allowlisted user. */
@Composable
fun UserListScreen(
    isDark: Boolean,
    onToggleTheme: () -> Unit,
    users: List<UserSummary>,
    busy: Boolean,
    error: String?,
    onRefresh: () -> Unit,
    onUserClick: (String) -> Unit,
) {
    Column(Modifier.fillMaxSize()) {
        AppTitleBar("wobbly", isDark, onToggleTheme)
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
            if (busy) LoadingIndicator()
            if (error != null) ErrorText(error)
            users.forEach { user ->
                UserCard(user, onClick = { onUserClick(user.username) })
                Spacer(Modifier.height(12.dp))
            }
            TextButton(onClick = onRefresh, modifier = Modifier.align(Alignment.CenterHorizontally)) {
                Text("Refresh")
            }
        }
    }
}

@Composable
private fun UserCard(user: UserSummary, onClick: () -> Unit) {
    Card(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    user.username,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
                Spacer(Modifier.weight(1f))
                val dotColor = if (user.logged_in) LocalStatusColors.current.good
                    else MaterialTheme.colorScheme.onSurfaceVariant
                Text(
                    if (user.logged_in) "● logged in" else "● offline",
                    color = dotColor,
                    style = MaterialTheme.typography.bodySmall,
                )
            }
            Spacer(Modifier.height(12.dp))
            TimeMeter("Time left", user.time_left_seconds, user.daily_limit_seconds)
            Spacer(Modifier.height(8.dp))
            TimeMeter("Playtime", user.playtime_left_seconds, null)
        }
    }
}

/** 3 · User detail — big values + quick actions (the primary use case). */
@Composable
fun UserDetailScreen(
    isDark: Boolean,
    onToggleTheme: () -> Unit,
    status: UserStatus?,
    busy: Boolean,
    error: String?,
    onBack: () -> Unit,
    onAdjustTime: (deltaSeconds: Int) -> Unit,
    onAdjustPlaytime: (deltaSeconds: Int) -> Unit,
) {
    Column(Modifier.fillMaxSize()) {
        AppTitleBar(status?.username ?: "…", isDark, onToggleTheme, onBack = onBack)
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
            if (busy) LoadingIndicator()
            if (error != null) ErrorText(error)
            if (status != null) {
                BigTimeCard(
                    caption = "Time left today",
                    secondsLeft = status.time_left_seconds,
                    limitSeconds = status.daily_limit_seconds,
                )
                Spacer(Modifier.height(12.dp))
                BigTimeCard(
                    caption = "Playtime left",
                    secondsLeft = status.playtime_left_seconds,
                    limitSeconds = status.playtime_limit_seconds,
                )
                Spacer(Modifier.height(16.dp))
                QuickAdjustButtons(
                    onMinus15 = { onAdjustTime(-900) },
                    onPlus15 = { onAdjustTime(900) },
                    onMinus30 = { onAdjustTime(-1800) },
                    onPlus30 = { onAdjustTime(1800) },
                )
                Spacer(Modifier.height(8.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                    TextButton(onClick = { onAdjustPlaytime(-900) }) { Text("− 15 min playtime") }
                    TextButton(onClick = { onAdjustPlaytime(900) }) { Text("+ 15 min playtime") }
                }
                Spacer(Modifier.height(12.dp))
                Text(
                    if (status.logged_in) "● Logged in · changes apply immediately"
                    else "● Offline · changes apply at next login",
                    color = if (status.logged_in) LocalStatusColors.current.good
                        else MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }
    }
}

@Composable
private fun BigTimeCard(caption: String, secondsLeft: Int?, limitSeconds: Int?) {
    val colors = LocalStatusColors.current
    val color = statusColor(secondsLeft, colors)
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Column(Modifier.padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(caption, style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(
                formatDuration(secondsLeft),
                style = MaterialTheme.typography.headlineLarge,
                fontWeight = FontWeight.Bold,
                color = color,
            )
            Spacer(Modifier.height(8.dp))
            TimeMeter("", secondsLeft, limitSeconds)
            if (limitSeconds != null) {
                Text(
                    "of ${formatDuration(limitSeconds)} daily limit",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun QuickAdjustButtons(
    onMinus15: () -> Unit,
    onPlus15: () -> Unit,
    onMinus30: () -> Unit,
    onPlus30: () -> Unit,
) {
    val colors = LocalStatusColors.current
    Column {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(onClick = onMinus15, modifier = Modifier.weight(1f)) {
                Text("− 15 min", color = colors.bad)
            }
            OutlinedButton(onClick = onPlus15, modifier = Modifier.weight(1f)) {
                Text("+ 15 min", color = colors.good)
            }
        }
        Spacer(Modifier.height(10.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedButton(onClick = onMinus30, modifier = Modifier.weight(1f)) {
                Text("− 30 min", color = colors.bad)
            }
            OutlinedButton(onClick = onPlus30, modifier = Modifier.weight(1f)) {
                Text("+ 30 min", color = colors.good)
            }
        }
    }
}
