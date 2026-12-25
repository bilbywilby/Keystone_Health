package com.example.socialmedia.core.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColors
import androidx.compose.material3.darkColors
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Provides light and dark color schemes following Material 3 guidelines
@Composable
fun MyAppTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val lightColorScheme = lightColors(
        primary = Color(0xFF6750A4),
        primaryContainer = Color(0xffeaddfa),
        onPrimary = Color(0xFFFFFFFF),
        secondary = Color(0xFF03DAC6),
        secondaryContainer = Color(0xFFCFFCFB),
        onSecondary = Color(0xFF000000),
        surface = Color(0xFFFafafa),
        onSurface = Color(0xFF212121),
        surfaceVariant = Color(0xFFE0E0E0),
        onSurfaceVariant = Color(0xFF757575),
        background = Color(0xFFFafafa),
        onBackground = Color(0xFF212121),
    )

    val darkColorScheme = darkColors(
        primary = Color(0xFF03DAC6),
        primaryContainer = Color(0xFF005F73),
        onPrimary = Color(0xFFFFFFFF),
        secondary = Color(0xFF6750A4),
        secondaryContainer = Color(0xFFEADDFA),
        onSecondary = Color(0xFF212121),
        surface = Color(0xFF16213E),
        onSurface = Color(0xFFFFFFFF),
        surfaceVariant = Color(0xFF0F3460),
        onSurfaceVariant = Color(0xFF757575),
        background = Color(0xFF1A1A2E),
        onBackground = Color(0xFFFFFFFF),
    )

    MaterialTheme(
        colors = if (darkTheme) darkColorScheme else lightColorScheme,
        typography = MaterialTheme.typography,
    ) {
        content()
    }
}