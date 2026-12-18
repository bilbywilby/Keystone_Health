package com.keystone.health.ui.audit

import androidx.compose.material3.ColorScheme
import androidx.compose.material3.Typography
import androidx.compose.runtime.remember
import androidx.compose.ui.test.assertIsNotSelected
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.sp
import androidx.lifecycle.SavedStateHandle
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.keystone.health.ui.theme.HighContrastLightColorScheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ClaimAuditScreenWithReadingModesSavedStateTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun highContrastAndLargeTextPreferences_surviveSavedStateHandleRestoration() {
        val sharedSavedStateHandle = SavedStateHandle()
        var activeViewModel by mutableStateOf(
            AuditInspectorViewModel(savedStateHandle = sharedSavedStateHandle)
        )
        var latestScheme: ColorScheme? = null
        var latestTypography: Typography? = null

        composeTestRule.setContent {
            ClaimAuditScreenWithReadingModes(
                viewModel = activeViewModel,
                darkTheme = false,
                onThemeObserved = { scheme, typography ->
                    latestScheme = scheme
                    latestTypography = typography
                }
            )
        }

        // Toggle High Contrast off and Large Text on
        composeTestRule.onNodeWithTag("high_contrast_filter_chip").performClick()
        composeTestRule.onNodeWithTag("large_text_filter_chip").performClick()
        composeTestRule.waitForIdle()

        composeTestRule.onNodeWithTag("high_contrast_filter_chip").assertIsNotSelected()
        composeTestRule.onNodeWithTag("large_text_filter_chip").assertIsSelected()
        composeTestRule.runOnIdle {
            assert(latestScheme?.surface != HighContrastLightColorScheme.surface)
            assert(latestTypography?.titleMedium?.fontSize == 18.4.sp)
            assert(latestTypography?.bodyMedium?.fontSize == 17.25.sp)
        }

        // Recreate ViewModel from the same SavedStateHandle to simulate process restoration
        composeTestRule.runOnUiThread {
            activeViewModel = AuditInspectorViewModel(savedStateHandle = sharedSavedStateHandle)
        }
        composeTestRule.waitForIdle()

        composeTestRule.onNodeWithTag("high_contrast_filter_chip").assertIsNotSelected()
        composeTestRule.onNodeWithTag("large_text_filter_chip").assertIsSelected()
        composeTestRule.runOnIdle {
            assert(latestScheme?.surface != HighContrastLightColorScheme.surface)
            assert(latestTypography?.titleMedium?.fontSize == 18.4.sp)
            assert(latestTypography?.bodyMedium?.fontSize == 17.25.sp)
        }
    }
}