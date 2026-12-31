package com.antigem.auditutils

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertNotNull
import org.junit.Test

class AuditValidatorsTest {

    @Test
    fun testRequireNonBlankPass() {
        assertNull(AuditValidators.requireNonBlank("ok", "field"))
    }

    @Test
    fun testRequireNonBlankFail() {
        assertEquals("Field field must not be blank", AuditValidators.requireNonBlank("  ", "field"))
    }

    @Test
    fun testInRangePass() {
        assertNull(AuditValidators.inRange(5, 1, 10, "x"))
    }

    @Test
    fun testInRangeFail() {
        assertEquals("Field x must be between 1 and 10", AuditValidators.inRange(20, 1, 10, "x"))
    }
}
