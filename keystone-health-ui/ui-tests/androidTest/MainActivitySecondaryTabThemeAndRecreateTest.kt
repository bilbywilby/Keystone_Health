package com.keystone.health.ui.audit

// androidTest source set (./gradlew connectedAndroidTest). Moved to
// src/androidTest/kotlin when the Gradle project layout is set up.
// Adapted: the top app bar title is "Claim Ledger" (title case).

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
class MainActivitySecondaryTabThemeAndRecreateTest {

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

    @Test
    fun themeChangesFromSecondaryTabSurviveClaimLedgerReturnAndActivityRecreation() {
        // Switch to PA Rate Explorer (secondary destination)
        composeTestRule
            .onNodeWithContentDescription("Navigate to PA Rate Explorer")
            .performClick()

        composeTestRule
            .onNodeWithText("Pennsylvania Rating Area Rate Filings")
            .assertIsDisplayed()

        // Select Dark Theme from TopAppBar menu while on PA Rate Explorer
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

        val persistedBeforeReturn = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.DARK, persistedBeforeReturn.themeMode)
        assertFalse(persistedBeforeReturn.dynamicColor)

        // Return to Claim Ledger and verify the screen renders with the updated store state
        composeTestRule
            .onNodeWithContentDescription("Navigate to Claim Ledger")
            .performClick()

        composeTestRule
            .onNodeWithText("Claim Ledger").assertExists()

        val persistedOnClaimLedger = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.DARK, persistedOnClaimLedger.themeMode)
        assertFalse(persistedOnClaimLedger.dynamicColor)

        // Recreate MainActivity and verify persisted preferences + Audit Integrity summary survive
        composeTestRule.activityRule.scenario.recreate()

        val persistedAfterRecreate = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.DARK, persistedAfterRecreate.themeMode)
        assertFalse(persistedAfterRecreate.dynamicColor)

        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled").assertExists()
    }
}
