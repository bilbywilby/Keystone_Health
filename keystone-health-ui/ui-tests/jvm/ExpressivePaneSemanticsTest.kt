package com.keystone.health.ui.m3.expressive

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.file.Files
import java.nio.file.Path

class ExpressivePaneSemanticsTest {
    @Test
    fun catalogUsesStableTestTagsAndSemantics() {
        val catalog = Files.readString(Path.of("../ui/m3/expressive/KeystoneExpressiveAddOns.kt"))
        assertTrue(catalog.contains("testTag("))
        assertTrue(catalog.contains("heading()"))
        assertTrue(catalog.contains("stateDescription"))
        assertTrue(catalog.contains("contentDescription"))
    }

    @Test
    fun directBillUsesSeparateActionTags() {
        val screen = Files.readString(Path.of("../ui/m3/directbill/DirectBillReviewScreen.kt"))
        assertTrue(screen.contains("direct_bill_review"))
        assertTrue(screen.contains("direct_bill_add_line"))
        assertTrue(screen.contains("direct_bill_generate_dispute"))
    }

    @Test
    fun expressiveCatalogHasTenEntries() {
        assertEquals(10, KeystoneExpressiveAddOns.size)
    }
}
