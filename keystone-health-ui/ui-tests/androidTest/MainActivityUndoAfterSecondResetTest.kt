package com.keystone.health.ui.audit

// androidTest source set (./gradlew connectedAndroidTest). Moved to
// src/androidTest/kotlin when the Gradle project layout is set up.

import android.content.Context
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.keystone.health.MainActivity
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityUndoAfterSecondResetTest {

    @get:Rule
    val composeTestRule = createAndroidComposeRule<MainActivity>()

    @Before
    fun seedCustomThemePreferencesBeforeTest() {
        // Isolate persisted theme state between tests.
        composeTestRule.activity
            .getSharedPreferences("keystone_theme_prefs", android.content.Context.MODE_PRIVATE)
            .edit().clear().commit()
        composeTestRule.activity.requestedOrientation =
            android.content.pm.ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        val store = KeystoneThemeStore(composeTestRule.activity)
        store.resetToDefaults()
        store.saveThemeMode(ThemeModeOption.DARK)
        store.saveDynamicColor(false)
        // Start the UI from the final seeded state, not the launch-time values.
        composeTestRule.activityRule.scenario.recreate()
    }

    @After
    fun restoreDefaultThemePreferences() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()
        KeystoneThemeStore(appContext).resetToDefaults()
    }

    @Test
    fun undoAfterSecondResetRestoresPriorThemeConfigurationAndPersistsAcrossRecreation() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()

        // Recreate once so MainActivity starts with seeded DARK + dynamicColor = false
        composeTestRule.activityRule.scenario.recreate()

        // Navigate to Audit Integrity and confirm seeded configuration renders
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        val resetButton = composeTestRule
            .onNodeWithContentDescription("Reset theme mode to Follow System and enable Dynamic Color")

        // 1. First reset -> Follow System + Dynamic Color enabled
        resetButton.performClick()
        assertEquals(ThemeModeOption.SYSTEM, KeystoneThemeStore(appContext).load().themeMode)
        assertTrue(KeystoneThemeStore(appContext).load().dynamicColor)

        composeTestRule
            .onNodeWithText("Theme reset to Follow System with Dynamic Color enabled.")
            .assertIsDisplayed()

        // 2. First Undo -> restores Dark Theme + Dynamic Color disabled
        composeTestRule
            .onNodeWithText("Undo")
            .assertIsDisplayed()
            .performClick()

        assertEquals(ThemeModeOption.DARK, KeystoneThemeStore(appContext).load().themeMode)
        assertFalse(KeystoneThemeStore(appContext).load().dynamicColor)

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        // 3. Second reset -> Follow System + Dynamic Color enabled
        resetButton.performClick()
        assertEquals(ThemeModeOption.SYSTEM, KeystoneThemeStore(appContext).load().themeMode)
        assertTrue(KeystoneThemeStore(appContext).load().dynamicColor)

        composeTestRule
            .onNodeWithText("Theme reset to Follow System with Dynamic Color enabled.")
            .assertIsDisplayed()

        // 4. Undo after second reset -> restores Dark Theme + Dynamic Color disabled
        composeTestRule
            .onNodeWithText("Undo")
            .assertIsDisplayed()
            .performClick()

        val afterSecondUndo = KeystoneThemeStore(appContext).load()
        assertEquals(ThemeModeOption.DARK, afterSecondUndo.themeMode)
        assertFalse(afterSecondUndo.dynamicColor)

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        // 5. Recreate MainActivity and verify restored theme configuration survives
        composeTestRule.activityRule.scenario.recreate()

        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        val afterRecreate = KeystoneThemeStore(appContext).load()
        assertEquals(ThemeModeOption.DARK, afterRecreate.themeMode)
        assertFalse(afterRecreate.dynamicColor)
    }
}
