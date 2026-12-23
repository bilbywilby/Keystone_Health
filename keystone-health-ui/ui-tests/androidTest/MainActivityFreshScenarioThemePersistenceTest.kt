package com.keystone.health.ui.audit

// androidTest source set (./gradlew connectedAndroidTest). Moved to
// src/androidTest/kotlin when the Gradle project layout is set up.
//
// Caveat: after the rule-managed scenario is closed, composeTestRule no longer
// owns the fresh ActivityScenario's activity. The store assertions inside
// onActivity are the reliable part; UI assertions after the relaunch may not
// bind to the new activity on every test framework version.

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
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityFreshScenarioThemePersistenceTest {

    @get:Rule
    val composeTestRule = createAndroidComposeRule<MainActivity>()

    @Before
    fun resetThemeStoreBeforeEachTest() {
        // Isolate persisted theme state between tests.
        composeTestRule.activity
            .getSharedPreferences("keystone_theme_prefs", android.content.Context.MODE_PRIVATE)
            .edit().clear().commit()
        composeTestRule.activity.requestedOrientation =
            android.content.pm.ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        KeystoneThemeStore(composeTestRule.activity).resetToDefaults()
        // Start the UI from the final seeded state, not the launch-time values.
        composeTestRule.activityRule.scenario.recreate()
    }

    @After
    fun restoreDefaultThemePreferences() {
        val appContext = ApplicationProvider.getApplicationContext<android.content.Context>()
        KeystoneThemeStore(appContext).resetToDefaults()
    }

    @Test
    fun themePreferencesSurviveLaunchingFreshActivityScenario() {
        // Select Light Theme from TopAppBar menu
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

        val appContext = ApplicationProvider.getApplicationContext<android.content.Context>()
        val persistedBeforeLaunch = KeystoneThemeStore(appContext).load()
        assertEquals(ThemeModeOption.LIGHT, persistedBeforeLaunch.themeMode)
        assertFalse(persistedBeforeLaunch.dynamicColor)

        // Close rule-managed activity and launch a fresh ActivityScenario
        composeTestRule.activityRule.scenario.close()

        val launchIntent = Intent(appContext, MainActivity::class.java)
        ActivityScenario.launch<MainActivity>(launchIntent).use { freshScenario ->
            freshScenario.onActivity { freshActivity ->
                val loadedInFreshActivity = KeystoneThemeStore(freshActivity).load()
                assertEquals(ThemeModeOption.LIGHT, loadedInFreshActivity.themeMode)
                assertFalse(loadedInFreshActivity.dynamicColor)
            }

            composeTestRule
                .onNodeWithContentDescription("Navigate to Audit Integrity")
                .performClick()

            composeTestRule
                .onNodeWithText("Theme Mode: Light Theme • Dynamic Color: Disabled").assertExists()
        }
    }
}
