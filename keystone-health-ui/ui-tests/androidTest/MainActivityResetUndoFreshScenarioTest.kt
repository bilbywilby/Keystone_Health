package com.keystone.health.ui.audit

// androidTest source set (./gradlew connectedAndroidTest). Moved to
// src/androidTest/kotlin when the Gradle project layout is set up.
//
// Caveat: after the rule-managed scenario is closed, composeTestRule no longer
// owns the fresh ActivityScenario's activity. The store assertions inside
// onActivity are the reliable part.

import android.content.Context
import android.content.Intent
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.core.app.ActivityScenario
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
class MainActivityResetUndoFreshScenarioTest {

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
        // The activity was launched before the seed above; recreate so the UI
        // starts from the seeded state instead of stale persisted values.
        composeTestRule.activityRule.scenario.recreate()
    }

    @After
    fun restoreDefaultThemePreferences() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()
        KeystoneThemeStore(appContext).resetToDefaults()
    }

    @Test
    fun resetAndUndoFromAuditIntegritySurviveLaunchingFreshActivityScenario() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()

        // Recreate once so MainActivity starts with seeded DARK + dynamicColor = false
        composeTestRule.activityRule.scenario.recreate()

        // Navigate to Audit Integrity and confirm seeded state renders
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        // Tap Reset Theme Defaults and confirm reset persists to SharedPreferences
        composeTestRule
            .onNodeWithContentDescription("Reset theme mode to Follow System and enable Dynamic Color")
            .performClick()

        val afterReset = KeystoneThemeStore(appContext).load()
        assertEquals(ThemeModeOption.SYSTEM, afterReset.themeMode)
        assertTrue(afterReset.dynamicColor)

        composeTestRule
            .onNodeWithText("Theme reset to Follow System with Dynamic Color enabled.")
            .assertIsDisplayed()

        // Tap Undo on the Snackbar and verify restoration persists to SharedPreferences
        composeTestRule
            .onNodeWithText("Undo")
            .assertIsDisplayed()
            .performClick()

        val afterUndo = KeystoneThemeStore(appContext).load()
        assertEquals(ThemeModeOption.DARK, afterUndo.themeMode)
        assertFalse(afterUndo.dynamicColor)

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        // Close the initial scenario and launch a fresh ActivityScenario
        composeTestRule.activityRule.scenario.close()

        val launchIntent = Intent(appContext, MainActivity::class.java)
        ActivityScenario.launch<MainActivity>(launchIntent).use { freshScenario ->
            freshScenario.onActivity { freshActivity ->
                val loadedInFreshActivity = KeystoneThemeStore(freshActivity).load()
                assertEquals(ThemeModeOption.DARK, loadedInFreshActivity.themeMode)
                assertFalse(loadedInFreshActivity.dynamicColor)
            }

            composeTestRule
                .onNodeWithContentDescription("Navigate to Audit Integrity")
                .performClick()

            composeTestRule
                .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()
        }
    }
}
