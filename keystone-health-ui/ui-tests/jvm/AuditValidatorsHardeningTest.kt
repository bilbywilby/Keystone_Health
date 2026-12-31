package com.antigem.auditutils

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class AuditValidatorsHardeningTest {

    @Test
    fun cptHcpcsValidation_acceptsFiveCharacterPublicCode() {
        assertNull(AuditValidators.validateCptHcpcs("99213"))
        assertNull(AuditValidators.validateCptHcpcs("J0696"))
    }

    @Test
    fun cptHcpcsValidation_rejectsMalformedCode() {
        assertNotNull(AuditValidators.validateCptHcpcs("991"))
        assertNotNull(AuditValidators.validateCptHcpcs("99213!"))
    }

    @Test
    fun npiValidation_acceptsValidLuhn80840Numbers() {
        assertNull(AuditValidators.validateNpi("1245319599"))
        assertNull(AuditValidators.validateNpi("1234567893"))
    }

    @Test
    fun npiValidation_rejectsInvalidChecksumsAndPrefixes() {
        assertNotNull(AuditValidators.validateNpi("1234567890"))
        assertNotNull(AuditValidators.validateNpi("1234567894"))
        assertNotNull(AuditValidators.validateNpi("0000000000"))
        assertNotNull(AuditValidators.validateNpi("12345"))
        assertNotNull(AuditValidators.validateNpi("123456789X"))
    }

    @Test
    fun centsAggregation_rejectsOverflowAndAcceptsMax() {
        assertNull(AuditValidators.validateCentsAggregation(Long.MAX_VALUE - 1L, 1L))
        assertNotNull(AuditValidators.validateCentsAggregation(Long.MAX_VALUE, 1L))
        try {
            AuditValidators.aggregateCents(Long.MAX_VALUE, 1L)
            throw AssertionError("Expected overflow")
        } catch (_: ArithmeticException) {
            // deterministic overflow guard
        }
    }

    @Test
    fun countyFipsValidation_acceptsPaFipsOnly() {
        assertNull(AuditValidators.validateCountyFips("42001"))
        assertNotNull(AuditValidators.validateCountyFips("06037"))
    }

    @Test
    fun centsRounding_isDeterministicHalfUp() {
        val rounded = java.math.BigDecimal("123.455")
            .movePointRight(2)
            .setScale(0, java.math.RoundingMode.HALF_UP)
            .longValueExact()
        assertNull(AuditValidators.validateNonNegativeCents(rounded))
        assertEquals(12346L, rounded)
    }

    @Test
    fun centsValidation_rejectsNegativeAmounts() {
        assertNull(AuditValidators.validateNonNegativeCents(0L))
        assertNotNull(AuditValidators.validateNonNegativeCents(-1L))
        assertNotNull(AuditValidators.validateNonNegativeCents(null))
    }
}
