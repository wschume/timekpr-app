package timekprapp.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.DarkMode
import androidx.compose.material.icons.filled.HourglassTop
import androidx.compose.material.icons.filled.LightMode
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import timekprapp.LocalStatusColors
import timekprapp.api.openUri
import timekprapp.formatDuration
import timekprapp.statusColor

const val BUYMEACOFFEE_URL = "https://www.buymeacoffee.com/yourname" // TODO: real BMC name

/** App title bar with the BuyMeACoffee icon and the theme toggle (all screens). */
@Composable
fun AppTitleBar(
    title: String,
    isDark: Boolean,
    onToggleTheme: () -> Unit,
    onBack: (() -> Unit)? = null,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.surface)
            .padding(horizontal = 8.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (onBack != null) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
            }
        }
        Icon(
            Icons.Filled.HourglassTop,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.primary,
        )
        Spacer(Modifier.width(8.dp))
        Text(
            title,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
        )
        Spacer(Modifier.weight(1f))
        BuyMeACoffeeButton()
        IconButton(onClick = onToggleTheme) {
            Icon(
                if (isDark) Icons.Filled.LightMode else Icons.Filled.DarkMode,
                contentDescription = "Toggle theme",
            )
        }
    }
}

/** BuyMeACoffee cup button — yellow circle with a drawn coffee cup. */
@Composable
fun BuyMeACoffeeButton(uri: String = BUYMEACOFFEE_URL) {
    val colors = LocalStatusColors.current
    Box(
        modifier = Modifier
            .size(36.dp)
            .clip(CircleShape)
            .background(colors.bmc)
            .clickable { openUri(uri) },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.size(20.dp)) {
            val ink = colors.bmcInk
            val w = size.width
            val h = size.height
            // cup body
            drawRoundRect(
                color = ink,
                topLeft = Offset(w * 0.15f, h * 0.38f),
                size = Size(w * 0.55f, h * 0.42f),
                cornerRadius = CornerRadius(w * 0.08f),
            )
            // handle
            drawArc(
                color = ink,
                startAngle = -90f,
                sweepAngle = 180f,
                useCenter = false,
                topLeft = Offset(w * 0.60f, h * 0.42f),
                size = Size(w * 0.28f, h * 0.30f),
                style = Stroke(width = w * 0.07f),
            )
            // steam
            drawLine(ink, Offset(w * 0.32f, h * 0.30f), Offset(w * 0.32f, h * 0.12f),
                strokeWidth = w * 0.06f, cap = StrokeCap.Round)
            drawLine(ink, Offset(w * 0.52f, h * 0.30f), Offset(w * 0.52f, h * 0.12f),
                strokeWidth = w * 0.06f, cap = StrokeCap.Round)
        }
    }
}

/** Label + colored value + progress bar for "time left" / "playtime left". */
@Composable
fun TimeMeter(
    label: String,
    secondsLeft: Int?,
    limitSeconds: Int?,
    modifier: Modifier = Modifier,
) {
    val colors = LocalStatusColors.current
    val color = statusColor(secondsLeft, colors)
    Column(modifier) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(
                label,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Text(
                formatDuration(secondsLeft),
                fontWeight = FontWeight.SemiBold,
                color = color,
            )
        }
        Spacer(Modifier.height(4.dp))
        LinearProgressIndicator(
            progress = {
                if (secondsLeft != null && limitSeconds != null && limitSeconds > 0)
                    (secondsLeft.toFloat() / limitSeconds).coerceIn(0f, 1f)
                else 0f
            },
            modifier = Modifier
                .fillMaxWidth()
                .height(8.dp)
                .clip(CircleShape),
            color = color,
            trackColor = colors.track,
        )
    }
}

@Composable
fun LoadingIndicator() {
    Box(Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
        CircularProgressIndicator()
    }
}

@Composable
fun ErrorText(message: String) {
    Text(
        message,
        color = LocalStatusColors.current.bad,
        style = MaterialTheme.typography.bodyMedium,
        modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
    )
}
