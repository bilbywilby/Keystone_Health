package com.keystone.health.ui.audit

// androidTest source set: needs the Compose test rule and AndroidJUnit4
// (./gradlew connectedAndroidTest). Moved to src/androidTest/kotlin when the
// Gradle project layout is set up.

import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoneThemeResetUndoUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun resetThemeShowsSnackbarAndUndoRestoresPreviousSettings() {
        var observedState = ThemePreferencesState(
            themeMode = ThemeModeOption.DARK,
            dynamicColor = false
        )

        composeTestRule.setContent {
            var prefs by remember { mutableStateOf(observedState) }

            MaterialTheme {
                KeystoneAdaptiveAuditScaffold(
                    claims = emptyList(),
                    integritySummary = AuditIntegritySummary(
                        manifestVerified = true,
                        offlineRulesetVersion = "PA-PY2027-v2.1",
                        localClaimCount = 0,
                        lastVerifiedTimestamp = "Verified in test"
                    ),
                    themePreferences = prefs,
                    onSelectThemeMode = { mode ->
                        prefs = prefs.copy(themeMode = mode)
                        observedState = prefs
                    },
                    onToggleDynamicColor = { enabled ->
                        prefs = prefs.copy(dynamicColor = enabled)
                        observedState = prefs
                    },
                    onResetThemePreferences = {
                        prefs = ThemePreferencesState(
                            themeMode = ThemeModeOption.SYSTEM,
                            dynamicColor = true
                        )
                        observedState = prefs
                    },
                    onRestoreThemePreferences = { previous ->
                        prefs = previous
                        observedState = prefs
                    },
                    onOpenStatute = {},
                    onStartAppealPacket = {}
                )
            }
        }

        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled")
            .assertIsDisplayed()

        composeTestRule
            .onNodeWithContentDescription("Reset theme mode to Follow System and enable Dynamic Color")
            .performClick()

        assertEquals(ThemeModeOption.SYSTEM, observedState.themeMode)
        assertTrue(observedState.dynamicColor)

        composeTestRule
            .onNodeWithText("Theme reset to Follow System with Dynamic Color enabled.")
            .assertIsDisplayed()

        composeTestRule
            .onNodeWithText("Undo")
            .assertIsDisplayed()
            .performClick()

        assertEquals(ThemeModeOption.DARK, observedState.themeMode)
        assertFalse(observedState.dynamicColor)

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled")
            .assertIsDisplayed()
    }
}
