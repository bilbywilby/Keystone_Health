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
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityThemePersistenceTest {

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
        val store = KeystoneThemeStore(composeTestRule.activity)
        store.resetToDefaults()
        // The activity read the store at launch; recreate so the UI starts from
        // the reset defaults instead of the previous test's persisted state.
        composeTestRule.activityRule.scenario.recreate()
    }

    @Test
    fun mainActivityAppliesUpdatedThemeAndPersistsAcrossActivityRecreation() {
        // Open TopAppBar theme menu and select Dark Theme
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText(ThemeModeOption.DARK.label)
            .assertIsDisplayed()
            .performClick()

        // Re-open TopAppBar theme menu and toggle Dynamic Color off
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText("Dynamic Color")
            .assertIsDisplayed()
            .performClick()

        // Navigate to Audit Integrity to inspect active theme summary
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        // Recreate MainActivity and confirm SharedPreferences + UI state survive
        composeTestRule.activityRule.scenario.recreate()

        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()

        val persistedAfterRecreate = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.DARK, persistedAfterRecreate.themeMode)
        assertFalse(persistedAfterRecreate.dynamicColor)
    }
}
