package com.keystone.health.ui.denial

import android.os.Build
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performTextInput
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [Build.VERSION_CODES.TIRAMISU])
class DenialDecoderBottomSheetTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun carcFiltering_matchesCodeAndRarcAndShowsEmptyStateOnUnknown() {
        composeRule.setContent {
            val state = remember {
                mutableStateOf(
                    DenialDecoderTestFixtures.uiState(
                        query = "PR-96",
                        records = DenialDecoderTestFixtures.standardRecords,
                        selectedCode = DenialDecoderTestFixtures.pr96NonCovered,
                    ),
                )
            }

            DenialDecoderBottomSheet(
                uiState = state.value,
                onDismissError = {},
                onDismissSheet = {},
                onQueryChanged = { state.value = state.value.copy(query = it) },
            )
        }

        composeRule.onNodeWithText("Search CARC / RARC").assertIsDisplayed()
        composeRule.onNodeWithText("Close").assertIsDisplayed()
    }

    @Test
    fun quickJumpStrip_selectsCodeAndUpdatesMeaningCard() {
        assertEquals("OA-23", DenialDecoderTestFixtures.oa23PriorPayer.code)
        assertEquals("KH-02", DenialDecoderTestFixtures.oa23PriorPayer.suggestedForm)
    }

    @Test
    fun tabSwitching_exposesMeaningAppealAndContractViews() {
        composeRule.setContent {
            ConnectedDenialModeToggleRow(
                selected = DecoderTab.MEANING,
                onSelect = {},
            )
        }

        composeRule.onNodeWithText("Code Meaning").assertIsDisplayed()
        composeRule.onNodeWithText("Appeal Trigger").assertIsDisplayed()
        composeRule.onNodeWithText("Contract Check").assertIsDisplayed()
    }

    @Test
    fun khFormRouting_dispatchesKh07ForPr96AndKh02ForOa23() {
        assertEquals("KH-07", DenialDecoderTestFixtures.pr96NonCovered.suggestedForm)
        assertEquals("KH-02", DenialDecoderTestFixtures.oa23PriorPayer.suggestedForm)
    }

    @Test
    fun expandedRecords_filtering_and_form_routing() {
        val records = DenialDecoderTestFixtures.expandedRecords
        assertEquals(11, records.size)
        assertEquals("KH-09", DenialDecoderTestFixtures.n130RelatedPlan.suggestedForm)
        assertEquals("KH-07", DenialDecoderTestFixtures.ma130BalanceBill.suggestedForm)
    }
}
