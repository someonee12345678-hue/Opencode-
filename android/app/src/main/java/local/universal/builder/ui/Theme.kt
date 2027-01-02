package local.universal.builder.ui

import android.provider.Settings
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp

val LocalReduceMotion = staticCompositionLocalOf { false }

private val AccentLight = Color(0xFF1F6F6B)
private val AccentContainerLight = Color(0xFFCDECE9)
private val OnAccentContainerLight = Color(0xFF0A3331)

private val AccentDark = Color(0xFF79D4CE)
private val AccentContainerDark = Color(0xFF174F4C)
private val OnAccentContainerDark = Color(0xFFD5F4F2)

private val BuilderLightColors = lightColorScheme(
    primary = AccentLight,
    onPrimary = Color.White,
    primaryContainer = AccentContainerLight,
    onPrimaryContainer = OnAccentContainerLight,
    secondary = Color(0xFF4B6361),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFDDE7E6),
    onSecondaryContainer = Color(0xFF1A2D2C),
    background = Color(0xFFF6F7F7),
    onBackground = Color(0xFF191C1C),
    surface = Color(0xFFFDFEFE),
    onSurface = Color(0xFF191C1C),
    surfaceVariant = Color(0xFFE7ECEB),
    onSurfaceVariant = Color(0xFF414948),
    outline = Color(0xFF717A79),
    error = Color(0xFFB3261E),
    onError = Color.White
)

private val BuilderDarkColors = darkColorScheme(
    primary = AccentDark,
    onPrimary = Color(0xFF003735),
    primaryContainer = AccentContainerDark,
    onPrimaryContainer = OnAccentContainerDark,
    secondary = Color(0xFFB1CCC9),
    onSecondary = Color(0xFF1C3533),
    secondaryContainer = Color(0xFF334B49),
    onSecondaryContainer = Color(0xFFCDE8E5),
    background = Color(0xFF111414),
    onBackground = Color(0xFFE1E3E2),
    surface = Color(0xFF181C1C),
    onSurface = Color(0xFFE1E3E2),
    surfaceVariant = Color(0xFF272E2E),
    onSurfaceVariant = Color(0xFFBFC8C7),
    outline = Color(0xFF899392),
    error = Color(0xFFF2B8B5),
    onError = Color(0xFF601410)
)

private val BuilderShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(22.dp),
    extraLarge = RoundedCornerShape(28.dp)
)

@Composable
fun BuilderTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val context = LocalContext.current
    val reduceMotion = remember(context) {
        val scale = runCatching {
            Settings.Global.getFloat(
                context.contentResolver,
                Settings.Global.ANIMATOR_DURATION_SCALE,
                1f
            )
        }.getOrDefault(1f)
        scale == 0f
    }

    val colors = if (darkTheme) BuilderDarkColors else BuilderLightColors

    CompositionLocalProvider(LocalReduceMotion provides reduceMotion) {
        MaterialTheme(
            colorScheme = colors,
            shapes = BuilderShapes,
            content = content
        )
    }
}
