package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule and AndroidJUnit4
// (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin when the
// Gradle project layout is set up.

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.printToString
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextClearance
import androidx.compose.ui.test.performImeAction
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoneEmptyClaimFilterUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()


    @Test
    fun showsEmptyStateWhenSearchAndFiltersMatchNoClaims() {
        val sampleClaims = listOf(
        ClaimAuditRecord(
            claimId = "CLM-3001",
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
            claimId = "CLM-3002",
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
        composeTestRule.setContent {
            MaterialTheme {
                KeystoneAdaptiveAuditScaffold(
                    claims = sampleClaims,
                    integritySummary = AuditIntegritySummary(
                        manifestVerified = true,
                        offlineRulesetVersion = "PA-PY2027-v2.1",
                        localClaimCount = sampleClaims.size,
                        lastVerifiedTimestamp = "Verified in empty-state test"
                    ),
                    themePreferences = ThemePreferencesState(),
                    onSelectThemeMode = {},
                    onToggleDynamicColor = {},
                    onOpenStatute = {},
                    onStartAppealPacket = {}
                )
            }
        }

        // Verify initial records render before filtering
        composeTestRule.assertClaimDisplayed("CLM-3001")
        composeTestRule.assertClaimDisplayed("CLM-3002")

        // Apply a rating area filter and a non-matching search term
        val searchField = composeTestRule
            .onNode(hasSetTextAction())

        composeTestRule.onNodeWithText("Filters").performClick()
        composeTestRule.onNodeWithText("RA2").performClick()
        searchField.performTextInput("NONEXISTENT-99999")
        searchField.performImeAction()

        // Filtered records are no longer displayed and empty-state guidance is visible
        composeTestRule.onNodeWithText("CLM-3001", substring = true).assertDoesNotExist()
        composeTestRule.onNodeWithText("CLM-3002", substring = true).assertDoesNotExist()
        composeTestRule
            .onNodeWithText("No claims match", substring = true, ignoreCase = true)
            .assertIsDisplayed()

        // Clearing filter and search restores records
        composeTestRule.onNodeWithText("RA2").performClick()
        composeTestRule.onNodeWithContentDescription("Clear search query").performClick()
        composeTestRule.assertClaimDisplayed("CLM-3001")
        composeTestRule.assertClaimDisplayed("CLM-3002")
    }
}
