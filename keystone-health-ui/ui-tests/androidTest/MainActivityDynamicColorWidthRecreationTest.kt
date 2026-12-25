package com.keystone.health.ui.audit

// androidTest source set (./gradlew connectedAndroidTest). Moved to
// src/androidTest/kotlin when the Gradle project layout is set up.
//
// Covers both width directions with dynamic color explicitly enabled (the
// default after resetToDefaults) across ActivityScenario.recreate().
// Width changes use requestedOrientation like the other adaptive width tests:
// Resources.updateConfiguration is deprecated and does not reliably deliver a
// configuration change to a running activity.

import android.content.pm.ActivityInfo
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.keystone.health.MainActivity
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityDynamicColorWidthRecreationTest {

    @get:Rule
    val composeRule = createAndroidComposeRule<MainActivity>()

    @Before
    fun resetThemePreferences() {
        // Isolate persisted theme state between tests.
        composeRule.activity
            .getSharedPreferences("keystone_theme_prefs", android.content.Context.MODE_PRIVATE)
            .edit().clear().commit()
        KeystoneThemeStore(composeRule.activity).resetToDefaults()
        // Start the UI from the final seeded state, not the launch-time values.
        composeRule.activityRule.scenario.recreate()
    }

    @After
    fun restoreDefaultOrientation() {
        composeRule.activityRule.scenario.onActivity { activity ->
            activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
        }
    }

    private fun setOrientation(orientation: Int) {
        composeRule.activityRule.scenario.onActivity { activity ->
            activity.requestedOrientation = orientation
        }
        composeRule.waitForIdle()
    }

    @Test
    fun compactToExpandedWidth_dynamicColorEnabled_persistsAcrossRecreate() {
        setOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT)

        // Dynamic color is enabled by the reset; confirm through the store.
        assertTrue(KeystoneThemeStore(composeRule.activity).load().dynamicColor)

        composeRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()
        composeRule
            .onNodeWithText(ThemeModeOption.SYSTEM.label)
            .assertIsDisplayed()
            .performClick()

        setOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE)
        composeRule.activityRule.scenario.recreate()
        composeRule.waitForIdle()

        composeRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()
        composeRule
            .onNodeWithText("Theme Mode: Follow System • Dynamic Color: Enabled").assertExists()

        val persisted = KeystoneThemeStore(composeRule.activity).load()
        assertEquals(ThemeModeOption.SYSTEM, persisted.themeMode)
        assertTrue(persisted.dynamicColor)
    }

    @Test
    fun expandedToCompactWidth_dynamicColorEnabled_persistsAcrossRecreate() {
        setOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE)

        composeRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()
        composeRule
            .onNodeWithText(ThemeModeOption.DARK.label)
            .assertIsDisplayed()
            .performClick()

        // Dynamic color stays enabled (reset default); never toggled off here.
        assertTrue(KeystoneThemeStore(composeRule.activity).load().dynamicColor)

        setOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT)
        composeRule.activityRule.scenario.recreate()
        composeRule.waitForIdle()

        composeRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()
        composeRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Enabled").assertExists()

        val persisted = KeystoneThemeStore(composeRule.activity).load()
        assertEquals(ThemeModeOption.DARK, persisted.themeMode)
        assertTrue(persisted.dynamicColor)
    }
}
