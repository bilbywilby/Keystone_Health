package com.keystone.health.ui.audit

// androidTest source set (./gradlew connectedAndroidTest). Moved to
// src/androidTest/kotlin when the Gradle project layout is set up.
//
// Adapted: the SnackbarHostState lives inside the scaffold and isn't reachable
// from an activity-level test, so dismissal is verified by letting the short
// snackbar time out (no Undo tapped) instead of calling
// currentSnackbarData?.dismiss() directly.

import android.content.Context
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.keystone.health.MainActivity
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainActivityDismissResetSnackbarTest {

    @get:Rule
    val composeTestRule = createAndroidComposeRule<MainActivity>()

    @Before
    fun seedCustomThemePreferencesBeforeTest() {
        val store = KeystoneThemeStore(composeTestRule.activity)
        store.resetToDefaults()
        store.saveThemeMode(ThemeModeOption.DARK)
        store.saveDynamicColor(false)
    }

    @After
    fun restoreDefaultThemePreferences() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()
        KeystoneThemeStore(appContext).resetToDefaults()
    }

    @Test
    fun dismissingResetSnackbarLeavesResetDefaultsIntactAcrossRecreation() {
        val appContext = ApplicationProvider.getApplicationContext<Context>()

        // Recreate once so MainActivity initializes from seeded DARK + dynamicColor = false
        composeTestRule.activityRule.scenario.recreate()

        // Navigate to Audit Integrity and confirm seeded preferences render
        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Dark Theme • Dynamic Color: Disabled")
            .assertIsDisplayed()

        // Trigger Reset Theme Defaults and confirm Snackbar + reset defaults appear
        composeTestRule
            .onNodeWithContentDescription("Reset theme mode to Follow System and enable Dynamic Color")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme reset to Follow System with Dynamic Color enabled.")
            .assertIsDisplayed()

        composeTestRule
            .onNodeWithText("Theme Mode: Follow System • Dynamic Color: Enabled")
            .assertIsDisplayed()

        assertEquals(ThemeModeOption.SYSTEM, KeystoneThemeStore(appContext).load().themeMode)
        assertTrue(KeystoneThemeStore(appContext).load().dynamicColor)

        // Let the short Snackbar time out without tapping Undo
        composeTestRule.waitUntil(timeoutMillis = 8_000) {
            composeTestRule
                .onAllNodesWithText("Theme reset to Follow System with Dynamic Color enabled.")
                .fetchSemanticsNodes()
                .isEmpty()
        }

        // Confirm reset defaults remain active in UI and SharedPreferences
        composeTestRule
            .onNodeWithText("Theme Mode: Follow System • Dynamic Color: Enabled")
            .assertIsDisplayed()

        assertEquals(ThemeModeOption.SYSTEM, KeystoneThemeStore(appContext).load().themeMode)
        assertTrue(KeystoneThemeStore(appContext).load().dynamicColor)

        // Recreate MainActivity and verify reset defaults survive recreation
        composeTestRule.activityRule.scenario.recreate()

        composeTestRule
            .onNodeWithContentDescription("Navigate to Audit Integrity")
            .performClick()

        composeTestRule
            .onNodeWithText("Theme Mode: Follow System • Dynamic Color: Enabled")
            .assertIsDisplayed()

        val afterRecreate = KeystoneThemeStore(appContext).load()
        assertEquals(ThemeModeOption.SYSTEM, afterRecreate.themeMode)
        assertTrue(afterRecreate.dynamicColor)
    }
}
