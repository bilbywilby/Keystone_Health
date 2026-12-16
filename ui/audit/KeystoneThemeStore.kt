package com.keystone.health.ui.audit

// Requires: android.content.SharedPreferences (no extra dependency) and
// androidx.compose.runtime.Immutable.

import android.content.Context
import androidx.compose.runtime.Immutable

@Immutable
data class PersistedThemePrefs(
    val themeMode: ThemeModeOption,
    val dynamicColor: Boolean
)

class KeystoneThemeStore(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences(
        PREFS_NAME,
        Context.MODE_PRIVATE
    )

    fun load(): PersistedThemePrefs {
        val rawMode = prefs.getString(KEY_THEME_MODE, ThemeModeOption.SYSTEM.name)
            .orEmpty()
        val parsedMode = runCatching { ThemeModeOption.valueOf(rawMode) }
            .getOrDefault(ThemeModeOption.SYSTEM)
        val dynamic = prefs.getBoolean(KEY_DYNAMIC_COLOR, true)
        return PersistedThemePrefs(
            themeMode = parsedMode,
            dynamicColor = dynamic
        )
    }

    fun saveThemeMode(mode: ThemeModeOption) {
        prefs.edit().putString(KEY_THEME_MODE, mode.name).apply()
    }

    fun saveDynamicColor(enabled: Boolean) {
        prefs.edit().putBoolean(KEY_DYNAMIC_COLOR, enabled).apply()
    }

    private companion object {
        const val PREFS_NAME = "keystone_theme_prefs"
        const val KEY_THEME_MODE = "theme_mode"
        const val KEY_DYNAMIC_COLOR = "dynamic_color"
    }
}
