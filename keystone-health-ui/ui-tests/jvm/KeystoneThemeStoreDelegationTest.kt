package com.keystone.health.ui.audit

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class KeystoneThemeStoreDelegationTest {

    @Test
    fun loadReturnsDefaultsWhenStoreIsEmpty() {
        val prefs = InMemorySharedPreferences()
        val store = KeystoneThemeStore(prefs)

        val loaded = store.load()

        assertEquals(ThemeModeOption.SYSTEM, loaded.themeMode)
        assertTrue(loaded.dynamicColor)
        assertEquals(ThemeModeOption.SYSTEM, store.currentPreferences.themeMode)
        assertTrue(store.currentPreferences.dynamicColor)
    }

    @Test
    fun saveThemeModeAndDynamicColorDelegateAndPersistAcrossReload() {
        val prefs = InMemorySharedPreferences()
        val store = KeystoneThemeStore(prefs)

        store.saveThemeMode(ThemeModeOption.DARK)
        store.saveDynamicColor(false)

        assertEquals(ThemeModeOption.DARK, store.currentPreferences.themeMode)
        assertFalse(store.currentPreferences.dynamicColor)

        val reloadedStore = KeystoneThemeStore(prefs)
        val reloaded = reloadedStore.load()

        assertEquals(ThemeModeOption.DARK, reloaded.themeMode)
        assertFalse(reloaded.dynamicColor)
        assertEquals(ThemeModeOption.DARK, reloadedStore.currentPreferences.themeMode)
        assertFalse(reloadedStore.currentPreferences.dynamicColor)
    }

    @Test
    fun resetToDefaultsDelegatesAndPersistsSystemAndDynamicColorEnabled() {
        val prefs = InMemorySharedPreferences()
        val store = KeystoneThemeStore(prefs)

        store.saveThemeMode(ThemeModeOption.LIGHT)
        store.saveDynamicColor(false)
        store.resetToDefaults()

        assertEquals(ThemeModeOption.SYSTEM, store.currentPreferences.themeMode)
        assertTrue(store.currentPreferences.dynamicColor)

        val reloadedStore = KeystoneThemeStore(prefs)
        val reloaded = reloadedStore.load()

        assertEquals(ThemeModeOption.SYSTEM, reloaded.themeMode)
        assertTrue(reloaded.dynamicColor)
    }

    @Test
    fun undoLastResetDelegatesSnapshotRestorationAndPersists() {
        val prefs = InMemorySharedPreferences()
        val store = KeystoneThemeStore(prefs)

        store.saveThemeMode(ThemeModeOption.DARK)
        store.saveDynamicColor(false)
        store.resetToDefaults()

        val undone = store.undoLastReset()

        assertTrue(undone)
        assertEquals(ThemeModeOption.DARK, store.currentPreferences.themeMode)
        assertFalse(store.currentPreferences.dynamicColor)

        val reloadedStore = KeystoneThemeStore(prefs)
        val reloaded = reloadedStore.load()

        assertEquals(ThemeModeOption.DARK, reloaded.themeMode)
        assertFalse(reloaded.dynamicColor)
    }

    @Test
    fun undoLastResetReturnsFalseWhenNoResetOccurred() {
        val prefs = InMemorySharedPreferences()
        val store = KeystoneThemeStore(prefs)

        store.saveThemeMode(ThemeModeOption.LIGHT)
        store.saveDynamicColor(true)

        val undone = store.undoLastReset()

        assertFalse(undone)
        assertEquals(ThemeModeOption.LIGHT, store.currentPreferences.themeMode)
        assertTrue(store.currentPreferences.dynamicColor)
    }

    @Test
    fun loadRecoversFromCorruptedStoredModeString() {
        val prefs = InMemorySharedPreferences()
        prefs.edit()
            .putString(PersistedThemeController.KEY_THEME_MODE, "CORRUPTED_VALUE")
            .putBoolean(PersistedThemeController.KEY_DYNAMIC_COLOR, false)
            .apply()

        val store = KeystoneThemeStore(prefs)
        val loaded = store.load()

        assertEquals(ThemeModeOption.SYSTEM, loaded.themeMode)
        assertFalse(loaded.dynamicColor)
    }
}
