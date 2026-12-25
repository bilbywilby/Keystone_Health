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
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityDestinationRecreationTest {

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
    fun mainActivityPreservesSelectedAuditDestinationAcrossRecreation() {
        // Select PA Rate Explorer from the adaptive navigation bar/rail
        composeTestRule
            .onNodeWithContentDescription("Navigate to PA Rate Explorer")
            .performClick()

        composeTestRule
            .onNodeWithText("Pennsylvania Rating Area Rate Filings")
            .assertIsDisplayed()

        // Recreate MainActivity and confirm PA Rate Explorer remains active
        composeTestRule.activityRule.scenario.recreate()

        composeTestRule
            .onNodeWithText("Pennsylvania Rating Area Rate Filings")
            .assertIsDisplayed()

        // Switch to Audit Integrity and confirm that destination also survives recreation
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Local Ledger & Manifest Verification")
            .assertIsDisplayed()

        composeTestRule.activityRule.scenario.recreate()

        composeTestRule
            .onNodeWithText("Local Ledger & Manifest Verification")
            .assertIsDisplayed()
    }
}
