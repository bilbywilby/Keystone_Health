package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule, AndroidJUnit4 and a
// device (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin
// when the Gradle project layout is set up.
//
// Adapted: the top app bar title is "Claim Ledger" (title case), not
// "CLAIM LEDGER"; assertDoesNotExist is imported explicitly.

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.keystone.health.MainActivity
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityReturnToClaimLedgerTest {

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
    fun navigatingAwayAndBackToClaimLedgerRestoresClaimLedgerScreen() {
        // Confirm Claim Ledger is active initially
        composeTestRule
            .onNodeWithText("Claim Ledger").assertExists()
        composeTestRule
            .onNode(hasSetTextAction())
            .assertIsDisplayed()

        // Navigate away to PA Rate Explorer
        composeTestRule
            .onNodeWithContentDescription("Navigate to PA Rate Explorer")
            .performClick()

        composeTestRule
            .onNodeWithText("Pennsylvania Rating Area Rate Filings")
            .assertIsDisplayed()
        composeTestRule
            .onNode(hasSetTextAction())
            .assertDoesNotExist()

        // Navigate away to Audit Integrity
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Local Ledger & Manifest Verification")
            .assertIsDisplayed()

        // Navigate back to Claim Ledger and verify FilteredClaimAuditScreen is restored
        composeTestRule
            .onNodeWithContentDescription("Navigate to Claim Ledger")
            .performClick()

        composeTestRule
            .onNodeWithText("Claim Ledger").assertExists()
        composeTestRule
            .onNode(hasSetTextAction())
            .assertIsDisplayed()
        composeTestRule
            .onNodeWithText("Pennsylvania Rating Area Rate Filings")
            .assertDoesNotExist()
        composeTestRule
            .onNodeWithText("Local Ledger & Manifest Verification")
            .assertDoesNotExist()
    }
}
