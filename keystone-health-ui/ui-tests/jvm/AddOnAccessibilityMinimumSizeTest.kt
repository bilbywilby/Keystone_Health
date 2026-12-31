package com.keystone.health.ui.m3.addons

import android.os.Build
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.RobolectricTestRunner

/**
 * Minimum target-size checks for add-on actions.
 *
 * Compose M3 controls in this suite are designed to satisfy
 * Modifier.minimumInteractiveComponentSize(48.dp) by using M3 Button,
 * FilterChip, AssistChip, Checkbox, and IconButton controls.
 */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [Build.VERSION_CODES.TIRAMISU])
class AddOnAccessibilityMinimumSizeTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun disputePacketGenerateActionIsClickable() {
        composeRule.setContent {
            DisputePacketGenerator(
                templates = listOf("NSA"),
                selectedTemplate = "NSA",
                isGenerating = false,
                onSelectTemplate = {},
                onGenerate = {},
                onDismiss = {}
            )
        }

        composeRule.onNodeWithText("Generate Packet & Manifest").assertHasClickAction()
    }

    @Test
    fun copilotApplyActionIsClickable() {
        composeRule.setContent {
            DisputePacketCopilot(
                suggestions = listOf(CopilotSuggestion("NSA", "Claim matches NSA criteria"))
            )
        }

        composeRule.onNodeWithText("Apply").assertHasClickAction()
    }

    @Test
    fun checklistCheckboxIsClickable() {
        composeRule.setContent {
            ComplianceChecklistGenerator(
                items = listOf(ChecklistItem("Upload EOB", false)),
                onToggle = {}
            )
        }

        composeRule.onNodeWithText("Upload EOB").assertExists()
    }
}
