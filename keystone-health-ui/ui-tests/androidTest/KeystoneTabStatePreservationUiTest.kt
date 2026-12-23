package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule and AndroidJUnit4
// (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin when the
// Gradle project layout is set up.

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performImeAction
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoneTabStatePreservationUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    private val sampleClaims = listOf(
        ClaimAuditRecord(
            claimId = "CLM-1001",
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
            lineItems = listOf(
                ClaimLineItem("L1", "99214", "Office visit", 1, 24_500, 13_200, 12_000)
            )
        ),
        ClaimAuditRecord(
            claimId = "CLM-1002",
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
            lineItems = listOf(
                ClaimLineItem("L2", "27447", "Knee arthroplasty", 1, 840_000, 0, 780_000)
            )
        )
    )

    @Test
    fun switchingTabsPreservesClaimLedgerSearchAndFilterState() {
        composeTestRule.setContent {
            MaterialTheme {
                KeystoneAdaptiveAuditScaffold(
                    claims = sampleClaims,
                    integritySummary = AuditIntegritySummary(
                        manifestVerified = true,
                        offlineRulesetVersion = "PA-PY2027-v2.1",
                        localClaimCount = sampleClaims.size,
                        lastVerifiedTimestamp = "Verified in tab state test"
                    ),
                    themePreferences = ThemePreferencesState(),
                    onSelectThemeMode = {},
                    onToggleDynamicColor = {},
                    onOpenStatute = {},
                    onStartAppealPacket = {}
                )
            }
        }

        // Start on Claim Ledger and verify both sample claims render initially
        composeTestRule.assertClaimDisplayed("CLM-1001")
        composeTestRule.assertClaimDisplayed("CLM-1002")

        // Apply a search query in the Claim Ledger search field
        val searchField = composeTestRule.onNode(hasSetTextAction())
        searchField.performTextInput("CLM-1001")
        searchField.performImeAction()

        // Apply rating area filter chip
        composeTestRule.onNodeWithText("Filters").performClick()
        composeTestRule.onNodeWithText("RA2").performClick()

        // CLM-1002 no longer matches the RA2 filter
        composeTestRule.onNodeWithText("CLM-1002", substring = true).assertDoesNotExist()

        // Switch away to PA Rate Explorer, then Audit Integrity
        composeTestRule
            .onNodeWithContentDescription("Navigate to PA Rate Explorer")
            .performClick()
        composeTestRule
            .onNodeWithText("Pennsylvania Rating Area Rate Filings")
            .assertIsDisplayed()

        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()
        composeTestRule
            .onNodeWithText("Local Ledger & Manifest Verification")
            .assertIsDisplayed()

        // Return to Claim Ledger and verify filtered state still shows CLM-1001 only
        composeTestRule
            .onNodeWithContentDescription("Navigate to Claim Ledger")
            .performClick()

        composeTestRule.assertClaimDisplayed("CLM-1001")
        composeTestRule.onNodeWithText("CLM-1002", substring = true).assertDoesNotExist()
    }
}
