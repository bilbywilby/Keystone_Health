package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule, AndroidJUnit4 and a
// device (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin
// when the Gradle project layout is set up.
//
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
class MainActivityThemeAcrossTabsTest {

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
        // The running activity keeps the values it started with; recreate so the
        // UI reflects the reset store rather than a previous test's state.
        composeTestRule.activityRule.scenario.recreate()
    }

    @Test
    fun themeChangesOnAnotherTabRemainActiveWhenReturningToClaimLedger() {
        // Switch away from Claim Ledger to PA Rate Explorer
        composeTestRule
            .onNodeWithContentDescription("Navigate to PA Rate Explorer")
            .performClick()

        composeTestRule
            .onNodeWithText("Pennsylvania Rating Area Rate Filings")
            .assertIsDisplayed()

        // Open TopAppBar theme menu while on PA Rate Explorer and select Light Theme
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText(ThemeModeOption.LIGHT.label)
            .assertIsDisplayed()
            .performClick()

        // Re-open TopAppBar theme menu and disable Dynamic Color
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText("Dynamic Color")
            .assertIsDisplayed()
            .performClick()

        // Verify persisted preferences immediately after menu changes
        val persistedOnSecondaryTab = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.LIGHT, persistedOnSecondaryTab.themeMode)
        assertFalse(persistedOnSecondaryTab.dynamicColor)

        // Return to Claim Ledger and verify the active screen and persisted theme remain intact
        composeTestRule
            .onNodeWithContentDescription("Navigate to Claim Ledger")
            .performClick()

        composeTestRule
            .onNodeWithText("Claim Ledger").assertExists()

        val persistedOnClaimLedger = KeystoneThemeStore(composeTestRule.activity).load()
        assertEquals(ThemeModeOption.LIGHT, persistedOnClaimLedger.themeMode)
        assertFalse(persistedOnClaimLedger.dynamicColor)

        // Confirm Audit Integrity reflects the same active configuration when visited
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Light Theme • Dynamic Color: Disabled").assertExists()
    }
}
