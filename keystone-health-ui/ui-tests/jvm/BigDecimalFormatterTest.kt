package com.antigem.auditutils

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class BigDecimalFormatterTest {

    @Test
    fun testNullReturnsNull() {
        assertNull(BigDecimalFormatter.format(null))
    }

    @Test
    fun testFormatsWithGrouping() {
        val df = java.math.BigDecimal("1234567.89")
        val result = BigDecimalFormatter.format(df)
        assertEquals("1,234,567.89", result)
    }

    @Test
    fun testFormatsCents() {
        val result = BigDecimalFormatter.formatCents(1234567L)
        assertEquals("12,345.67", result)
    }
}
