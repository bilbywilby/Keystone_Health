package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule and AndroidJUnit4
// (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin when the
// Gradle project layout is set up.
//
// Adapted: statute citation chips are always visible on a card, so isolation
// is asserted on the line-item rows, which only render when expanded.

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoneClaimCardIsolationUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    private val firstClaim = ClaimAuditRecord(
        claimId = "CLM-6001",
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
    )

    private val secondClaim = ClaimAuditRecord(
        claimId = "CLM-6002",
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

    @Test
    fun expandingOneClaimCardOnlyTriggersAppealActionForThatClaim() {
        var appealStartedClaim: ClaimAuditRecord? = null
        var appealInvokeCount = 0

        composeTestRule.setContent {
            MaterialTheme {
                KeystoneAdaptiveAuditScaffold(
                    claims = listOf(firstClaim, secondClaim),
                    integritySummary = AuditIntegritySummary(
                        manifestVerified = true,
                        offlineRulesetVersion = "PA-PY2027-v2.1",
                        localClaimCount = 2,
                        lastVerifiedTimestamp = "Verified in card appeal isolation test"
                    ),
                    themePreferences = ThemePreferencesState(),
                    onSelectThemeMode = {},
                    onToggleDynamicColor = {},
                    onOpenStatute = {},
                    onStartAppealPacket = { claim ->
                        appealStartedClaim = claim
                        appealInvokeCount += 1
                    }
                )
            }
        }

        // Expand only CLM-6001 and trigger its appeal packet action
        composeTestRule
            .onNodeWithContentDescription("Expand claim CLM-6001 details")
            .performClick()

        composeTestRule
            .onNodeWithText("45 CFR 149.110")
            .assertIsDisplayed()

        // CLM-6002 remains collapsed: its line-item row is not rendered
        composeTestRule
            .onNodeWithText("27447 • Knee arthroplasty")
            .assertDoesNotExist()

        composeTestRule
            .onNodeWithContentDescription("Start appeal packet for claim CLM-6001")
            .performClick()

        assertEquals(1, appealInvokeCount)
        assertEquals(firstClaim, appealStartedClaim)
        assertNotEquals(secondClaim, appealStartedClaim)
    }
}
