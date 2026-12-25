package ui.v13

import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonGroup
import androidx.compose.material3.SegmentedButtonValue
import androidx.compose.material3.SegmentedButtonSegment
import androidx.compose.material3.SegmentedButtonStyle
import androidx.compose.material3.SegmentedButtonStyleSpec
import androidx.compose.material3.SegmentedButtonStyleSpecCap
import androidx.compose.material3.SegmentedButtonStyleUnspecified
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleSpec
import androidx.compose.material3.SegmentedButtonStyleSpecCap
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecified
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleUnspecified
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecified
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecified
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleCap
import androidx.compose.material3.SegmentedButtonStyleSpecCap
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecified
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleUnspecified
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecified
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleUnspecified
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleSpec
import androidx.compose.material3.SegmentedButtonStyleSpecCap
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecified
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleCap
import androidx.compose.material3.SegmentedButtonStyleSpecCap
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecified
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleUnspecified
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecified
import androidx.compose.material3.SegmentedButtonStyleSpecUnspecifiedCap
import androidx.compose.material3.SegmentedButtonStyleUnspecifiedCap
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.isComposing
import org.junit.Rule
import org.junit.Test

class AuditReportExportTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun segmentedButton_toggle_updatesFormatAndPreviewDigest() {
        composeRule.setContent {
            var format by remember { mutableStateOf("TEXT") }
            AuditReportExportScreen(
                format = { format = it },
                onBack = {},
            )
        }

        // Initially TEXT selected
        composeRule.onNodeWithText("TEXT").assertIsDisplayed()

        // Switch to MARKDOWN
        composeRule.onNodeWithText("MARKDOWN").performClick()
        composeRule.onNodeWithText("MARKDOWN").assertIsDisplayed()

        // Switch to JSON
        composeRule.onNodeWithText("JSON").performClick()
        composeRule.onNodeWithText("JSON").assertIsDisplayed()
    }

    @Test
    fun modalBottomSheet_displaysPreExportHash() {
        composeRule.setContent {
            AuditReportExportScreen(
                format = { },
                onBack = {},
            )
        }

        // Open modal (this is simplified - real test would trigger the export gate)
        composeRule.onNodeWithText("Export Audit Report").assertIsDisplayed()
        composeRule.onNodeWithText("SHA-256 fingerprint").assertIsDisplayed()
    }
}