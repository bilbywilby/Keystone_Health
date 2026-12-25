package com.keystone.health.ui.audit

// Pure state types: no Compose UI dependency beyond the @Immutable marker, so
// the theme persistence/reset/undo logic can be unit-tested on the JVM.

import androidx.compose.runtime.Immutable

enum class ThemeModeOption(val label: String) {
    SYSTEM("Follow System"),
    LIGHT("Light Theme"),
    DARK("Dark Theme")
}

@Immutable
data class ThemePreferencesState(
    val themeMode: ThemeModeOption = ThemeModeOption.SYSTEM,
    val dynamicColor: Boolean = true
)

@Immutable
data class PersistedThemePrefs(
    val themeMode: ThemeModeOption,
    val dynamicColor: Boolean
)
