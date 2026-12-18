package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule and AndroidJUnit4
// (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin when the
// Gradle project layout is set up.

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoneClaimCardActionsUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    private val targetClaim = ClaimAuditRecord(
        claimId = "CLM-5001",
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

    private val otherClaim = ClaimAuditRecord(
        claimId = "CLM-5002",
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
    fun expandedClaimCardInvokesStatuteAndAppealPacketCallbacks() {
        var openedStatute: String? = null
        var appealStartedClaim: ClaimAuditRecord? = null

        composeTestRule.setContent {
            MaterialTheme {
                KeystoneAdaptiveAuditScaffold(
                    claims = listOf(targetClaim, otherClaim),
                    integritySummary = AuditIntegritySummary(
                        manifestVerified = true,
                        offlineRulesetVersion = "PA-PY2027-v2.1",
                        localClaimCount = 2,
                        lastVerifiedTimestamp = "Verified in card action callback test"
                    ),
                    themePreferences = ThemePreferencesState(),
                    onSelectThemeMode = {},
                    onToggleDynamicColor = {},
                    onOpenStatute = { citation -> openedStatute = citation },
                    onStartAppealPacket = { claim -> appealStartedClaim = claim }
                )
            }
        }

        // Expand CLM-5001 so its appeal packet control renders
        composeTestRule.scrollToAndClick(hasContentDescription("Expand claim CLM-5001 details"))

        composeTestRule.tryScrollTo(hasText("45 CFR 149.110"))
        composeTestRule.onNodeWithText("45 CFR 149.110").performClick()

        assertEquals("45 CFR 149.110", openedStatute)

        composeTestRule.scrollToAndClick(hasContentDescription("Start appeal packet for claim CLM-5001"))

        assertEquals(targetClaim, appealStartedClaim)
    }
}
