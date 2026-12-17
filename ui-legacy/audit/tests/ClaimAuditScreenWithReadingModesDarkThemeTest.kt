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
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.keystone.health.ui.theme.HighContrastDarkColorScheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ClaimAuditScreenWithReadingModesDarkThemeTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun darkThemeWithHighContrastEnabled_appliesHighContrastDarkColorScheme() {
        var latestScheme: ColorScheme? = null
        var latestTypography: Typography? = null

        composeTestRule.setContent {
            val viewModel = remember { AuditInspectorViewModel() }

            ClaimAuditScreenWithReadingModes(
                viewModel = viewModel,
                darkTheme = true,
                onThemeObserved = { scheme, typography ->
                    latestScheme = scheme
                    latestTypography = typography
                }
            )
        }

        composeTestRule.onNodeWithTag("high_contrast_filter_chip").assertIsSelected()
        composeTestRule.runOnIdle {
            assert(latestScheme?.surface == HighContrastDarkColorScheme.surface)
            assert(latestScheme?.background == HighContrastDarkColorScheme.background)
            assert(latestScheme?.primary == HighContrastDarkColorScheme.primary)
            assert(latestTypography != null)
        }

        composeTestRule.onNodeWithTag("high_contrast_filter_chip").performClick()
        composeTestRule.waitForIdle()

        composeTestRule.onNodeWithTag("high_contrast_filter_chip").assertIsNotSelected()
        composeTestRule.runOnIdle {
            assert(latestScheme?.surface != HighContrastDarkColorScheme.surface)
            assert(latestScheme?.primary != HighContrastDarkColorScheme.primary)
        }
    }

    @Test
    fun darkThemeHighContrastAndLargeText_applyDarkSchemeAndScaledTypographyTogether() {
        var latestScheme: ColorScheme? = null
        var latestTypography: Typography? = null

        composeTestRule.setContent {
            val viewModel = remember { AuditInspectorViewModel() }

            ClaimAuditScreenWithReadingModes(
                viewModel = viewModel,
                darkTheme = true,
                onThemeObserved = { scheme, typography ->
                    latestScheme = scheme
                    latestTypography = typography
                }
            )
        }

        composeTestRule.onNodeWithTag("high_contrast_filter_chip").assertIsSelected()
        composeTestRule.onNodeWithTag("large_text_filter_chip").assertIsNotSelected()

        composeTestRule.onNodeWithTag("large_text_filter_chip").performClick()
        composeTestRule.waitForIdle()

        composeTestRule.onNodeWithTag("high_contrast_filter_chip").assertIsSelected()
        composeTestRule.onNodeWithTag("large_text_filter_chip").assertIsSelected()
        composeTestRule.runOnIdle {
            assert(latestScheme?.surface == HighContrastDarkColorScheme.surface)
            assert(latestScheme?.background == HighContrastDarkColorScheme.background)
            assert(latestScheme?.primary == HighContrastDarkColorScheme.primary)
            assert(latestTypography?.titleMedium?.fontSize == 18.4.sp)
            assert(latestTypography?.bodyMedium?.fontSize == 17.25.sp)
        }
    }

    @Test
    fun darkThemeBothReadingModesToggledOff_clearsHighContrastAndRestoresBaseTypography() {
        var latestScheme: ColorScheme? = null
        var latestTypography: Typography? = null

        composeTestRule.setContent {
            val viewModel = remember { AuditInspectorViewModel() }

            ClaimAuditScreenWithReadingModes(
                viewModel = viewModel,
                darkTheme = true,
                onThemeObserved = { scheme, typography ->
                    latestScheme = scheme
                    latestTypography = typography
                }
            )
        }

        // Turn Large Text on first so both modes are active before turning both off
        composeTestRule.onNodeWithTag("large_text_filter_chip").performClick()
        composeTestRule.waitForIdle()
        composeTestRule.onNodeWithTag("high_contrast_filter_chip").assertIsSelected()
        composeTestRule.onNodeWithTag("large_text_filter_chip").assertIsSelected()

        // Toggle High Contrast off
        composeTestRule.onNodeWithTag("high_contrast_filter_chip").performClick()
        composeTestRule.waitForIdle()

        // Toggle Large Text off
        composeTestRule.onNodeWithTag("large_text_filter_chip").performClick()
        composeTestRule.waitForIdle()

        composeTestRule.onNodeWithTag("high_contrast_filter_chip").assertIsNotSelected()
        composeTestRule.onNodeWithTag("large_text_filter_chip").assertIsNotSelected()
        composeTestRule.runOnIdle {
            assert(latestScheme?.surface != HighContrastDarkColorScheme.surface)
            assert(latestScheme?.background != HighContrastDarkColorScheme.background)
            assert(latestScheme?.primary != HighContrastDarkColorScheme.primary)
            assert(latestTypography?.titleMedium?.fontSize == 16.sp)
            assert(latestTypography?.bodyMedium?.fontSize == 15.sp)
        }
    }
}