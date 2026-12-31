package com.antigem.directbill

import org.junit.Assert.assertTrue
import org.junit.Test

class DirectBillIntakeTest {
    @Test
    fun validIntakeConstructs() {
        val line = DirectBillLine("L1", "99213", "Office visit", 1, 12500, 10000, 9800)
        val intake = DirectBillIntake("Hospital A", "2026-12-31", listOf(line))
        assertTrue(intake.lines.size == 1)
    }

    @Test
    fun invalidNegativeCentsFailsClosed() {
        try {
            DirectBillIntake("Hospital A", "2026-12-31", listOf(
                DirectBillLine("L1", "99213", "Office visit", 1, -1, 10000, 9800)
            ))
            throw AssertionError("Expected negative cents rejection")
        } catch (_: IllegalArgumentException) {
            // fail closed
        }
    }
}
