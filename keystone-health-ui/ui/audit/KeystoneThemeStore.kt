package com.keystone.health.ui.audit

// Requires: android.content.SharedPreferences (no extra dependency).

import android.content.Context
import android.content.SharedPreferences

class KeystoneThemeStore internal constructor(
    private val controller: PersistedThemeController
) {
    constructor(context: Context) : this(
        controller = PersistedThemeController(
            prefs = context.applicationContext.getSharedPreferences(
                PREFS_NAME,
                Context.MODE_PRIVATE
            )
        )
    )

    internal constructor(prefs: SharedPreferences) : this(
        controller = PersistedThemeController(prefs = prefs)
    )

    val currentPreferences: ThemePreferencesState
        get() = controller.current

    fun load(): PersistedThemePrefs {
        val state = controller.reloadFromStorage()
        return PersistedThemePrefs(
            themeMode = state.themeMode,
            dynamicColor = state.dynamicColor
        )
    }

    fun saveThemeMode(mode: ThemeModeOption) {
        controller.selectThemeMode(mode)
    }

    fun saveDynamicColor(enabled: Boolean) {
        controller.toggleDynamicColor(enabled)
    }

    fun resetToDefaults() {
        controller.resetToDefaults()
    }

    fun undoLastReset(): Boolean = controller.undoLastReset()

    private companion object {
        const val PREFS_NAME = "keystone_theme_prefs"
    }
}
