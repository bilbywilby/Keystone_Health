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
class MainActivityAdaptiveWidthThemePersistenceTest {

    @get:Rule
    val composeTestRule = createAndroidComposeRule<MainActivity>()

    @Before
    fun resetThemeStoreBeforeEachTest() {
        // Isolate persisted theme state between tests.
        composeTestRule.activity
            .getSharedPreferences("keystone_theme_prefs", android.content.Context.MODE_PRIVATE)
            .edit().clear().commit()
        composeTestRule.activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        KeystoneThemeStore(composeTestRule.activity).resetToDefaults()
        // The activity read the store at launch; recreate so the UI starts from
        // the reset defaults instead of the previous test's persisted state.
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
    fun themePreferencesSurviveCompactToExpandedWindowWidthChangeAndRecreation() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()

        // Ensure starting state is compact / portrait with default theme preferences
        composeTestRule.activityRule.scenario.onActivity { activity ->
            activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        }

        // Select Dark Theme from TopAppBar menu while in compact width
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText(ThemeModeOption.DARK.label)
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

        assertEquals(ThemeModeOption.DARK, KeystoneThemeStore(appContext).load().themeMode)
        assertFalse(KeystoneThemeStore(appContext).load().dynamicColor)

        // Transition to expanded width (landscape / wide window) and verify persistence
        composeTestRule.activityRule.scenario.onActivity { activity ->
            activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
        }
        composeTestRule.waitForIdle()

        assertEquals(ThemeModeOption.DARK, KeystoneThemeStore(appContext).load().themeMode)
        assertFalse(KeystoneThemeStore(appContext).load().dynamicColor)

        // Recreate MainActivity in the expanded width state and inspect Audit Integrity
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
