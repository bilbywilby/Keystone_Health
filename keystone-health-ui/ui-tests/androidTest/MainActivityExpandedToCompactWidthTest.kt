package com.keystone.health.ui.audit

// androidTest source set (./gradlew connectedAndroidTest). Moved to
// src/androidTest/kotlin when the Gradle project layout is set up.

import android.content.Context
import android.content.pm.ActivityInfo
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
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityExpandedToCompactWidthTest {

    @get:Rule
    val composeTestRule = createAndroidComposeRule<MainActivity>()

    @Before
    fun seedExpandedOrientationAndResetStore() {
        // Isolate persisted theme state between tests.
        composeTestRule.activity
            .getSharedPreferences("keystone_theme_prefs", android.content.Context.MODE_PRIVATE)
            .edit().clear().commit()
        composeTestRule.activityRule.scenario.onActivity { activity ->
            activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
        }
        composeTestRule.waitForIdle()
        KeystoneThemeStore(composeTestRule.activity).resetToDefaults()
        // Start the UI from the final seeded state, not the launch-time values.
        composeTestRule.activityRule.scenario.recreate()
    }

    @After
    fun restoreDefaultThemePreferencesAndOrientation() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()
        KeystoneThemeStore(appContext).resetToDefaults()
        composeTestRule.activityRule.scenario.onActivity { activity ->
            activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
        }
    }

    @Test
    fun themePreferencesSurviveExpandedToCompactWindowWidthChangeAndRecreation() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()

        // Select Light Theme from TopAppBar menu while in expanded / landscape width
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText(ThemeModeOption.LIGHT.label)
            .assertIsDisplayed()
            .performClick()

        // Re-open TopAppBar menu and disable Dynamic Color
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText("Dynamic Color")
            .assertIsDisplayed()
            .performClick()

        assertEquals(ThemeModeOption.LIGHT, KeystoneThemeStore(appContext).load().themeMode)
        assertFalse(KeystoneThemeStore(appContext).load().dynamicColor)

        // Transition back to compact / portrait width and confirm persistence
        composeTestRule.activityRule.scenario.onActivity { activity ->
            activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        }
        composeTestRule.waitForIdle()

        assertEquals(ThemeModeOption.LIGHT, KeystoneThemeStore(appContext).load().themeMode)
        assertFalse(KeystoneThemeStore(appContext).load().dynamicColor)

        // Recreate MainActivity in the compact width state and verify Audit Integrity summary
        composeTestRule.activityRule.scenario.recreate()

        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Light Theme • Dynamic Color: Disabled").assertExists()

        val afterRecreate = KeystoneThemeStore(appContext).load()
        assertEquals(ThemeModeOption.LIGHT, afterRecreate.themeMode)
        assertFalse(afterRecreate.dynamicColor)
    }
}
