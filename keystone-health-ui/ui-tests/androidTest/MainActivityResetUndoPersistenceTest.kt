package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule, AndroidJUnit4 and a
// device (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin
// when the Gradle project layout is set up.

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.keystone.health.MainActivity
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityResetUndoPersistenceTest {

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

    @Test
    fun resetAndUndoFromAuditIntegrityPersistInMainActivityAcrossRecreation() {
        // Recreate once so MainActivity starts with seeded DARK + dynamicColor = false
        composeTestRule.activityRule.scenario.recreate()

        // Navigate to Audit Integrity and confirm seeded preferences render
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        // Tap Reset Theme Defaults and confirm reset persists to SharedPreferences
        composeTestRule
            .onNodeWithContentDescription("Reset theme mode to Follow System and enable Dynamic Color")
            .performClick()

        val afterReset = KeystoneThemeStore(composeTestRule.activity).load()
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

        val afterUndo = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.DARK, afterUndo.themeMode)
        assertFalse(afterUndo.dynamicColor)

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        // Recreate MainActivity and confirm restored DARK + dynamicColor = false survives
        composeTestRule.activityRule.scenario.recreate()

        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        val afterRecreate = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.DARK, afterRecreate.themeMode)
        assertFalse(afterRecreate.dynamicColor)
    }
}
