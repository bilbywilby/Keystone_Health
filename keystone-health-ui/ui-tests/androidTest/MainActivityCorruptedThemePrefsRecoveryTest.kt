package com.keystone.health.ui.audit

// androidTest source set (./gradlew connectedAndroidTest). Moved to
// src/androidTest/kotlin when the Gradle project layout is set up.

import android.content.Context
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.keystone.health.MainActivity
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityCorruptedThemePrefsRecoveryTest {

    @get:Rule
    val composeTestRule = createAndroidComposeRule<MainActivity>()

    @Before
    fun seedCorruptedThemeModeInSharedPreferences() {
        composeTestRule.activity.requestedOrientation =
            android.content.pm.ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        val prefs = composeTestRule.activity.getSharedPreferences(
            "keystone_theme_prefs",
            Context.MODE_PRIVATE
        )
        prefs.edit()
            .putString("theme_mode", "INVALID_CORRUPTED_THEME_MODE")
            .putBoolean("dynamic_color", false)
            .commit()
        // Start the UI from the final seeded state, not the launch-time values.
        composeTestRule.activityRule.scenario.recreate()
    }

    @After
    fun restoreDefaultThemePreferences() {
        KeystoneThemeStore(composeTestRule.activity).resetToDefaults()
    }

    @Test
    fun mainActivityRecoversToDefaultThemeModeWhenSharedPreferencesModeIsCorrupted() {
        // Recreate MainActivity so initial composition reads the corrupted SharedPreferences entry
        composeTestRule.activityRule.scenario.recreate()

        val loadedAfterCorruption = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.SYSTEM, loadedAfterCorruption.themeMode)
        assertFalse(loadedAfterCorruption.dynamicColor)

        // Navigate to Audit Integrity and confirm fallback theme mode renders cleanly
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Follow System • Dynamic Color: Disabled").assertExists()
    }
}
