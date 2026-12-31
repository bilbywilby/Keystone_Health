package com.keystone.health.ui.audit

import org.junit.Assert.assertTrue
import org.junit.Test

class DirectBillCatalogNavigationTest {
    @Test
    fun directBillDestinationAndCatalogArePresent() {
        val scaffold = java.nio.file.Files.readString(
            java.nio.file.Path.of("../ui/audit/KeystoneAdaptiveAuditScaffold.kt")
        )
        val catalog = java.nio.file.Files.readString(
            java.nio.file.Path.of("../ui/audit/AddOnCatalogScreen.kt")
        )
        assertTrue(scaffold.contains("DIRECT_BILL"))
        assertTrue(scaffold.contains("DirectBillReviewPlaceholder"))
        assertTrue(catalog.contains("Direct Hospital Bill Review"))
    }
}
