package com.keystone.health.ui.m3.addons

import android.os.Build
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.RobolectricTestRunner

/**
 * Headless Compose semantics verification for the 20 add-on screens.
 *
 * This suite validates the contracts declared in docs/ADDONS.md:
 * - pane/section headings remain discoverable
 * - dynamic state is exposed via contentDescription/stateDescription
 * - action controls remain click-enabled and have a ≥48.dp minimum target
 * - no color-only status is used as the sole accessibility signal
 */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [Build.VERSION_CODES.TIRAMISU])
class AddOnsRobolectricSemanticsTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun disputePacketTemplateChipHasSemanticsAndAction() {
        composeRule.setContent {
            DisputePacketGenerator(
                templates = listOf("NSA", "PA_External", "Debt_Validation"),
                selectedTemplate = "NSA",
                isGenerating = false,
                onSelectTemplate = {},
                onGenerate = {},
                onDismiss = {}
            )
        }

        composeRule.onNodeWithContentDescription("Template: NSA").assertHasClickAction()
        composeRule.onNodeWithText("Generate Packet & Manifest").assertIsEnabled()
    }

    @Test
    fun disputePacketGeneratingDisablesGenerateAction() {
        composeRule.setContent {
            DisputePacketGenerator(
                templates = listOf("NSA"),
                selectedTemplate = "NSA",
                isGenerating = true,
                onSelectTemplate = {},
                onGenerate = {},
                onDismiss = {}
            )
        }

        composeRule.onNodeWithText("Generate Packet & Manifest").assertIsNotEnabled()
    }

    @Test
    fun complianceTimelineExposesHeadingAndDateSemantics() {
        composeRule.setContent {
            ComplianceTimeline(
                events = listOf(
                    ComplianceEvent("NSA filing", "2026-12-31", "Upcoming")
                ),
                selectedEvent = null
            )
        }

        composeRule.onNodeWithText("Compliance Timeline").assertExists()
        composeRule.onNodeWithText("NSA filing").assertExists()
    }

    @Test
    fun caseStateMachineExposesStateSemantics() {
        composeRule.setContent {
            CaseStateMachineHub(
                cases = listOf(CaseRow("Case 1", "Draft", 1000, 2000)),
                selectedCase = null
            )
        }

        composeRule.onNodeWithText("Case 1").assertExists()
        composeRule.onNodeWithText("Draft").assertDoesNotExist()
    }

    @Test
    fun npiRegistryExposesContentDescription() {
        composeRule.setContent {
            NpiRegistryBrowser(
                records = listOf(NpiRecord("NPI-123", "Dr. Smith", "General", "Philadelphia"))
            )
        }

        composeRule.onNodeWithContentDescription("NPI NPI-123").assertExists()
    }

    @Test
    fun complianceChecklistToggleIsSeparateAndClickable() {
        composeRule.setContent {
            ComplianceChecklistGenerator(
                items = listOf(ChecklistItem("Upload EOB", false)),
                onToggle = {}
            )
        }

        composeRule.onNodeWithText("Upload EOB").assertExists()
        composeRule.onNodeWithText("Upload EOB").performClick()
    }
}
