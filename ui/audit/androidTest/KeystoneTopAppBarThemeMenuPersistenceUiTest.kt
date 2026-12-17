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
class KeystoneTopAppBarThemeMenuPersistenceUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun selectingThemeModeAndTogglingDynamicColorFromTopAppBarPersistsToStore() {
        val prefs = InMemorySharedPreferences()
        val store = KeystoneThemeStore(prefs)
        val initialLoaded = store.load()

        composeTestRule.setContent {
            var themeMode by remember { mutableStateOf(initialLoaded.themeMode) }
            var dynamicColorEnabled by remember { mutableStateOf(initialLoaded.dynamicColor) }

            val themePreferences = remember(themeMode, dynamicColorEnabled) {
                ThemePreferencesState(
                    themeMode = themeMode,
                    dynamicColor = dynamicColorEnabled
                )
            }

            MaterialTheme {
                KeystoneAdaptiveAuditScaffold(
                    claims = emptyList(),
                    integritySummary = AuditIntegritySummary(
                        manifestVerified = true,
                        offlineRulesetVersion = "PA-PY2027-v2.1",
                        localClaimCount = 0,
                        lastVerifiedTimestamp = "Verified in menu persistence test"
                    ),
                    themePreferences = themePreferences,
                    onSelectThemeMode = { selected ->
                        store.saveThemeMode(selected)
                        themeMode = store.currentPreferences.themeMode
                    },
                    onToggleDynamicColor = { enabled ->
                        store.saveDynamicColor(enabled)
                        dynamicColorEnabled = store.currentPreferences.dynamicColor
                    },
                    onResetThemePreferences = {
                        store.resetToDefaults()
                        themeMode = store.currentPreferences.themeMode
                        dynamicColorEnabled = store.currentPreferences.dynamicColor
                    },
                    onRestoreThemePreferences = { previous ->
                        if (!store.undoLastReset()) {
                            store.saveThemeMode(previous.themeMode)
                            store.saveDynamicColor(previous.dynamicColor)
                        }
                        themeMode = store.currentPreferences.themeMode
                        dynamicColorEnabled = store.currentPreferences.dynamicColor
                    },
                    onOpenStatute = {},
                    onStartAppealPacket = {}
                )
            }
        }

        // Open TopAppBar theme menu and select Light Theme
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText(ThemeModeOption.LIGHT.label)
            .assertIsDisplayed()
            .performClick()

        assertEquals(ThemeModeOption.LIGHT, KeystoneThemeStore(prefs).load().themeMode)

        // Re-open TopAppBar theme menu and toggle Dynamic Color off
        composeTestRule
            .onNodeWithContentDescription("Theme and dynamic color options")
            .performClick()

        composeTestRule
            .onNodeWithText("Dynamic Color")
            .assertIsDisplayed()
            .performClick()

        val persistedAfterToggle = KeystoneThemeStore(prefs).load()
        assertEquals(ThemeModeOption.LIGHT, persistedAfterToggle.themeMode)
        assertFalse(persistedAfterToggle.dynamicColor)

        // Navigate to Audit Integrity and confirm active persisted configuration renders
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Light Theme • Dynamic Color: Disabled")
            .assertIsDisplayed()
        assertTrue(KeystoneThemeStore(prefs).currentPreferences.themeMode == ThemeModeOption.LIGHT)
    }
}
