package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule and AndroidJUnit4
// (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin when the
// Gradle project layout is set up.
//
// Adapted: statute citation chips are always visible on the card, so the test
// asserts on the line-item rows, which are the content gated by expansion.

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoneClaimCardExpandCollapseUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    private val sampleClaims = listOf(
        ClaimAuditRecord(
            claimId = "CLM-4001",
            providerName = "Lehigh Valley Physician Group",
            carrierName = "Keystone Commercial Health",
            ratingArea = "RA2",
            serviceDate = "2026-11-04",
            appealDeadline = "2026-12-30",
            status = AuditStatus.FLAGGED_OVERCHARGE,
            totalBilledCents = 24_500,
            totalAllowedCents = 13_200,
            patientResponsibilityCents = 4_800,
            statuteCitations = listOf("45 CFR 149.110"),
            lineItems = listOf(ClaimLineItem("L1", "99214", "Office visit", 1, 24_500, 13_200, 12_000))
        ),
        ClaimAuditRecord(
            claimId = "CLM-4002",
            providerName = "Penn State Health Milton S. Hershey",
            carrierName = "Keystone Commercial Health",
            ratingArea = "RA7",
            serviceDate = "2026-10-01",
            appealDeadline = "2027-01-15",
            status = AuditStatus.APPEAL_WINDOW_OPEN,
            totalBilledCents = 840_000,
            totalAllowedCents = 0,
            patientResponsibilityCents = 840_000,
            statuteCitations = listOf("PA SB 1071"),
            lineItems = listOf(ClaimLineItem("L2", "27447", "Knee arthroplasty", 1, 840_000, 0, 780_000))
        )
    )

    @Test
    fun expandingAndCollapsingClaimAuditCardTogglesLineItemDetails() {
        composeTestRule.setContent {
            MaterialTheme {
                KeystoneAdaptiveAuditScaffold(
                    claims = sampleClaims,
                    integritySummary = AuditIntegritySummary(
                        manifestVerified = true,
                        offlineRulesetVersion = "PA-PY2027-v2.1",
                        localClaimCount = sampleClaims.size,
                        lastVerifiedTimestamp = "Verified in card expand/collapse test"
                    ),
                    themePreferences = ThemePreferencesState(),
                    onSelectThemeMode = {},
                    onToggleDynamicColor = {},
                    onOpenStatute = {},
                    onStartAppealPacket = {}
                )
            }
        }

        // Initially collapsed: claim header IDs are visible, line-item rows are hidden
        composeTestRule.onNodeWithText("CLM-4001").assertIsDisplayed()
        composeTestRule.onNodeWithText("CLM-4002").assertIsDisplayed()
        composeTestRule.onNodeWithText("99214 • Office visit").assertDoesNotExist()
        composeTestRule.onNodeWithText("27447 • Knee arthroplasty").assertDoesNotExist()

        // Expand CLM-4001 card to reveal its line-item details
        composeTestRule
            .onNodeWithContentDescription("Expand claim CLM-4001 details")
            .performClick()

        composeTestRule.onNodeWithText("99214 • Office visit").assertIsDisplayed()
        // The other claim card stays collapsed
        composeTestRule.onNodeWithText("27447 • Knee arthroplasty").assertDoesNotExist()

        // Collapse CLM-4001 card and confirm expanded details are removed
        composeTestRule
            .onNodeWithContentDescription("Collapse claim CLM-4001 details")
            .performClick()

        composeTestRule.onNodeWithText("99214 • Office visit").assertDoesNotExist()
    }
}
