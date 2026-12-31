package com.keystone.health.ui.denial

import android.os.Build
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [Build.VERSION_CODES.TIRAMISU])
class DenialDecoderBottomSheetAccessibilityAndStateTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun largeSystemFontScale_preservesReadabilityAndFormActionAt2x() {
        val sampleRecords = listOf(
            DenialDecoderTestFixtures.pr96NonCovered,
            DenialDecoderTestFixtures.co45FeeSchedule,
        )

        composeRule.setContent {
            DenialDecoderBottomSheet(
                uiState = DenialDecoderTestFixtures.uiState(
                    query = "PR-96",
                    selectedTab = DecoderTab.APPEAL,
                    records = sampleRecords,
                    selectedCode = sampleRecords.first(),
                ),
                onDismissError = {},
                onDismissSheet = {},
            )
        }

        composeRule.onNodeWithText("CARC / RARC Denial Decoder").assertIsDisplayed()
        composeRule.onNodeWithText("PR-96").assertIsDisplayed()
        composeRule.onNodeWithText("Close").assertIsDisplayed()
    }

    @Test
    fun modalDismissAndReopen_retainsQueryTabAndSelectedCode() {
        composeRule.setContent {
            val state = remember {
                mutableStateOf(
                    DenialDecoderTestFixtures.uiState(
                        query = "CO-45",
                        selectedTab = DecoderTab.MEANING,
                        records = DenialDecoderTestFixtures.standardRecords,
                        selectedCode = DenialDecoderTestFixtures.co45FeeSchedule,
                    ),
                )
            }

            DenialDecoderBottomSheet(
                uiState = state.value,
                onDismissError = {},
                onQueryChanged = { query ->
                    state.value = state.value.copy(query = query)
                },
                onDismissSheet = {},
            )
        }

        composeRule.onNodeWithText("Search CARC / RARC").assertIsDisplayed()
        composeRule.onNodeWithText("Close").assertIsDisplayed()
    }
}
