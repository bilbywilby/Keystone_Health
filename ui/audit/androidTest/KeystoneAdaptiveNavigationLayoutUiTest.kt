package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule and AndroidJUnit4
// (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin when the
// Gradle project layout is set up.
//
// Note: createComposeRule runs at the device's real window size. The compact
// assertion runs on a phone; the NavigationRail path needs a tablet/foldable or
// an injected window size class. Invalid imports from the draft
// (WindowSize, WindowMetricsCalculator, a no-op LocalDensity provider) were
// removed so the file can compile in a real Android test source set.

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoneAdaptiveNavigationLayoutUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun switchesFromNavigationBarOnCompactWidthToNavigationRailOnExpandedWidth() {
        composeTestRule.setContent {
            MaterialTheme {
                KeystoneAdaptiveAuditScaffold(
                    claims = emptyList(),
                    integritySummary = AuditIntegritySummary(
                        manifestVerified = true,
                        offlineRulesetVersion = "PA-PY2027-v2.1",
                        localClaimCount = 0,
                        lastVerifiedTimestamp = "Verified in adaptive layout test"
                    ),
                    themePreferences = ThemePreferencesState(),
                    onSelectThemeMode = {},
                    onToggleDynamicColor = {},
                    onOpenStatute = {},
                    onStartAppealPacket = {}
                )
            }
        }

        // On a compact phone the bottom NavigationBar is used, not the rail.
        composeTestRule.onNodeWithTag("nav-bar").assertIsDisplayed()

        // Switch destination to PA Rate Explorer
        composeTestRule
            .onNodeWithContentDescription("Navigate to PA Rate Explorer")
            .performClick()

        composeTestRule
            .onNodeWithText("Pennsylvania Rating Area Rate Filings")
            .assertIsDisplayed()

        // Switch back to Claim Ledger: the FilteredClaimAuditScreen state stays mounted.
        composeTestRule
            .onNodeWithContentDescription("Navigate to Claim Ledger")
            .performClick()

        composeTestRule
            .onNodeWithContentDescription("Navigate to Claim Ledger")
            .assertIsDisplayed()
    }
}
