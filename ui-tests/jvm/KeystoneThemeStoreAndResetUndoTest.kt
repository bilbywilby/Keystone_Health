package com.keystone.health.ui.audit

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class KeystoneThemeStoreAndResetUndoTest {

    @Test
    fun defaultsWhenPreferencesAreEmpty() {
        val prefs = InMemorySharedPreferences()
        val controller = PersistedThemeController(prefs)

        assertEquals(ThemeModeOption.SYSTEM, controller.current.themeMode)
        assertTrue(controller.current.dynamicColor)
    }

    @Test
    fun persistsThemeModeAndDynamicColorAcrossReload() {
        val prefs = InMemorySharedPreferences()
        val firstSession = PersistedThemeController(prefs)

        firstSession.selectThemeMode(ThemeModeOption.DARK)
        firstSession.toggleDynamicColor(false)

        val secondSession = PersistedThemeController(prefs)
        assertEquals(ThemeModeOption.DARK, secondSession.current.themeMode)
        assertFalse(secondSession.current.dynamicColor)
    }

    @Test
    fun fallsBackToSystemModeWhenStoredEnumValueIsInvalid() {
        val prefs = InMemorySharedPreferences()
        prefs.edit()
            .putString(PersistedThemeController.KEY_THEME_MODE, "UNKNOWN_MODE")
            .putBoolean(PersistedThemeController.KEY_DYNAMIC_COLOR, false)
            .apply()

        val controller = PersistedThemeController(prefs)
        assertEquals(ThemeModeOption.SYSTEM, controller.current.themeMode)
        assertFalse(controller.current.dynamicColor)
    }

    @Test
    fun resetRestoresSystemAndDynamicColorAndPersists() {
        val prefs = InMemorySharedPreferences()
        val controller = PersistedThemeController(prefs)

        controller.selectThemeMode(ThemeModeOption.LIGHT)
        controller.toggleDynamicColor(false)
        controller.resetToDefaults()

        assertEquals(ThemeModeOption.SYSTEM, controller.current.themeMode)
        assertTrue(controller.current.dynamicColor)

        val reloaded = PersistedThemeController(prefs)
        assertEquals(ThemeModeOption.SYSTEM, reloaded.current.themeMode)
        assertTrue(reloaded.current.dynamicColor)
    }

    @Test
    fun undoRestoresSnapshotBeforeResetAndPersistsAcrossReload() {
        val prefs = InMemorySharedPreferences()
        val controller = PersistedThemeController(prefs)

        controller.selectThemeMode(ThemeModeOption.DARK)
        controller.toggleDynamicColor(false)
        controller.resetToDefaults()

        val undone = controller.undoLastReset()
        assertTrue(undone)
        assertEquals(ThemeModeOption.DARK, controller.current.themeMode)
        assertFalse(controller.current.dynamicColor)

        val reloaded = PersistedThemeController(prefs)
        assertEquals(ThemeModeOption.DARK, reloaded.current.themeMode)
        assertFalse(reloaded.current.dynamicColor)
    }

    @Test
    fun undoWithoutPriorResetReturnsFalseAndLeavesStateUnchanged() {
        val prefs = InMemorySharedPreferences()
        val controller = PersistedThemeController(prefs)

        controller.selectThemeMode(ThemeModeOption.LIGHT)
        controller.toggleDynamicColor(true)

        assertFalse(controller.undoLastReset())
        assertEquals(ThemeModeOption.LIGHT, controller.current.themeMode)
        assertTrue(controller.current.dynamicColor)
    }
}
