package com.keystone.health.ui.m3.expressive

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ExpressiveAddOnCatalogTest {
    @Test
    fun catalogContainsTenUniqueAddOns() {
        assertEquals(10, KeystoneExpressiveAddOns.size)
        assertEquals(10, KeystoneExpressiveAddOns.map { it.id }.distinct().size)
    }

    @Test
    fun everyAddOnHasDisplayAndStatusText() {
        KeystoneExpressiveAddOns.forEach { entry ->
            assertTrue(entry.title.isNotBlank())
            assertTrue(entry.description.isNotBlank())
            assertTrue(entry.status.isNotBlank())
        }
    }
}
