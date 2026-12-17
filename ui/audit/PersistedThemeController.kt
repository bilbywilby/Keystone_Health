package com.keystone.health.ui.audit

// Production state machine for theme preferences: persistence, reset snapshot,
// and undo. Kept free of Compose UI so it is unit-testable on the JVM.

import android.content.SharedPreferences

class PersistedThemeController(
    private val prefs: SharedPreferences
) {
    var current: ThemePreferencesState = loadFromPrefs()
        private set

    var lastResetSnapshot: ThemePreferencesState? = null
        private set

    private fun loadFromPrefs(): ThemePreferencesState {
        val rawMode = prefs.getString(KEY_THEME_MODE, ThemeModeOption.SYSTEM.name).orEmpty()
        val parsedMode = runCatching { ThemeModeOption.valueOf(rawMode) }
            .getOrDefault(ThemeModeOption.SYSTEM)
        val dynamic = prefs.getBoolean(KEY_DYNAMIC_COLOR, true)
        return ThemePreferencesState(
            themeMode = parsedMode,
            dynamicColor = dynamic
        )
    }

    fun selectThemeMode(mode: ThemeModeOption) {
        current = current.copy(themeMode = mode)
        prefs.edit().putString(KEY_THEME_MODE, mode.name).apply()
    }

    fun toggleDynamicColor(enabled: Boolean) {
        current = current.copy(dynamicColor = enabled)
        prefs.edit().putBoolean(KEY_DYNAMIC_COLOR, enabled).apply()
    }

    fun resetToDefaults() {
        lastResetSnapshot = current
        val defaults = ThemePreferencesState(
            themeMode = ThemeModeOption.SYSTEM,
            dynamicColor = true
        )
        current = defaults
        prefs.edit()
            .putString(KEY_THEME_MODE, defaults.themeMode.name)
            .putBoolean(KEY_DYNAMIC_COLOR, defaults.dynamicColor)
            .apply()
    }

    fun undoLastReset(): Boolean {
        val snapshot = lastResetSnapshot ?: return false
        current = snapshot
        lastResetSnapshot = null
        prefs.edit()
            .putString(KEY_THEME_MODE, snapshot.themeMode.name)
            .putBoolean(KEY_DYNAMIC_COLOR, snapshot.dynamicColor)
            .apply()
        return true
    }

    fun reloadFromStorage(): ThemePreferencesState {
        current = loadFromPrefs()
        return current
    }

    companion object {
        const val KEY_THEME_MODE = "theme_mode"
        const val KEY_DYNAMIC_COLOR = "dynamic_color"
    }
}
