package com.keystone.health.ui.audit

import android.os.Build
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onNodeWithTag
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [Build.VERSION_CODES.TIRAMISU])
class AddOnCatalogNavigationTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun catalogShowsCoreAndWildcardSections() {
        composeRule.setContent {
            AddOnCatalogScreen()
        }

        composeRule.onNodeWithTag("add_on_catalog").assertExists()
        composeRule.onNodeWithText("Keystone Health Add-Ons").assertExists()
        composeRule.onNodeWithText("Core Add-Ons").assertExists()
        composeRule.onNodeWithText("Wildcard Add-Ons").assertExists()
    }

    @Test
    fun catalogIncludesAtLeastOneOriginalAndWildcardAddOn() {
        composeRule.setContent {
            AddOnCatalogScreen()
        }

        composeRule.onNodeWithText("Dispute-Packet Generator").assertExists()
        composeRule.onNodeWithText("Compliance Timeline").assertExists()
    }
}
