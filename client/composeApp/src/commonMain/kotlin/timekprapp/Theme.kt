package timekprapp

import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/** Status/theme colors that have no Material 3 slot (from docs/design/mockup.html). */
data class StatusColors(
    val good: Color,
    val warn: Color,
    val bad: Color,
    val track: Color,
    val bmc: Color,
    val bmcInk: Color,
)

val LightStatusColors = StatusColors(
    good = Color(0xFF2E7D32),
    warn = Color(0xFF9A6400),
    bad = Color(0xFFB3261E),
    track = Color(0xFFDDE3E8),
    bmc = Color(0xFFFFDD00),
    bmcInk = Color(0xFF3A2E00),
)

val DarkStatusColors = StatusColors(
    good = Color(0xFF8BD49A),
    warn = Color(0xFFF0BD6E),
    bad = Color(0xFFF2A9A2),
    track = Color(0xFF2C363B),
    bmc = Color(0xFFFFDD00),
    bmcInk = Color(0xFF3A2E00),
)

val LocalStatusColors = staticCompositionLocalOf { LightStatusColors }

val LightColorScheme = lightColorScheme(
    primary = Color(0xFF00696D),
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFC8ECEE),
    onPrimaryContainer = Color(0xFF002022),
    background = Color(0xFFEEF1F4),
    onBackground = Color(0xFF1A1C1E),
    surface = Color(0xFFFFFFFF),
    onSurface = Color(0xFF1A1C1E),
    surfaceVariant = Color(0xFFE4E9EE),
    onSurfaceVariant = Color(0xFF5C6670),
    outline = Color(0xFFCFD6DD),
)

val DarkColorScheme = darkColorScheme(
    primary = Color(0xFF80D4D8),
    onPrimary = Color(0xFF00363A),
    primaryContainer = Color(0xFF0B4F53),
    onPrimaryContainer = Color(0xFFB5EEF0),
    background = Color(0xFF0F1416),
    onBackground = Color(0xFFE4E9EB),
    surface = Color(0xFF1A2124),
    onSurface = Color(0xFFE4E9EB),
    surfaceVariant = Color(0xFF232C30),
    onSurfaceVariant = Color(0xFF9AA7AD),
    outline = Color(0xFF3A464C),
)

/** Color coding: green > 1 h, yellow 15–60 min, red < 15 min. */
fun statusColor(secondsLeft: Int?, colors: StatusColors): Color = when {
    secondsLeft == null -> colors.track
    secondsLeft > 3600 -> colors.good
    secondsLeft >= 900 -> colors.warn
    else -> colors.bad
}

fun formatDuration(seconds: Int?): String {
    if (seconds == null) return "—"
    val hours = seconds / 3600
    val minutes = (seconds % 3600) / 60
    return if (hours > 0) {
        "$hours h ${minutes.toString().padStart(2, '0')} min"
    } else {
        "$minutes min"
    }
}
