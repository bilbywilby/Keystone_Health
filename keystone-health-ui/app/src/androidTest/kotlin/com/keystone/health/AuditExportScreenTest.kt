package com.keystone.health

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AuditExportScreenTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun exportScreen_showsBilingualActions() {
        composeRule.setContent {
            AuditExportScreen(defaultSummary = "Keystone Health - audit summary\nEntries: 0\n")
        }

        composeRule.onNodeWithText("Keystone Health Audit").assertIsDisplayed()
        composeRule.onNodeWithContentDescription("Export audit summary / Exportar resumen de auditoría").assertIsDisplayed()
        composeRule.onNodeWithContentDescription("Import EOB or document / Importar EOB o documento").assertIsDisplayed()
        composeRule.onNodeWithText("Ready / Listo").assertIsDisplayed()
    }
}
